"""The print files on the printer (its SD card or USB stick): read and written over FTPS, found by name or content,
and the grams per AMS slot of a print from its file.
"""
from __future__ import annotations

import ftplib
import os
import re
import ssl
from typing import Optional

from . import bambu, printercerts, zips


LIST_MAX = 20 * 1024 * 1024      # bytes of one list of files (more than 100000 names)


class _ImplicitFTP(ftplib.FTP_TLS):
    """FTPS with implicit TLS (port 990), as spoken by Bambu printers."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._sock = None

    @property
    def sock(self):
        return self._sock

    @sock.setter
    def sock(self, value):
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value)
        self._sock = value

    def retrlines(self, cmd, callback=None):
        """A list of files without an end would fill the memory."""
        left = LIST_MAX

        def one(line: str) -> None:
            nonlocal left
            left -= len(line) + 50
            if left < 0:
                raise ValueError("Print file too large")      # (the words for a file that is)
            callback(line)
        return super().retrlines(cmd, one if callback else None)

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, session=self.sock.session)
        return conn, size


def _ftp(cfg: dict):
    f = _ImplicitFTP(context=bambu.tls(), timeout=60)
    f.connect(cfg["ip"], 990)
    f.login(bambu.USER, cfg["code"])
    f.prot_p()
    printercerts.note(cfg, 990, lambda: f.sock)
    return f


class NotYet(Exception):
    """#188: the print file is not (yet) there or the slot mapping not (yet) reported: ask again a little later."""


def same_time(a: Optional[float], b: Optional[float]) -> bool:
    """Two durations in minutes that can belong to the same print (False if one is unknown)."""
    return bool(a and b) and abs(a - b) <= max(3, 0.05 * max(a, b))


def guess_slots(fils: list, loaded: list, used: set) -> dict:
    """Slots for the filaments of a print file when the printer doesn't report the mapping (the A1 only sends it once,
    at the start of a print: lost when PixxelSpool starts later). Only if there is no doubt, otherwise {}.
    fils: [(type, RRGGBB, grams)], loaded: bambu.trays(), used: names of the slots seen feeding the nozzle in this print."""
    # with one nozzle several filaments come from the AMS, not from the external spool; if it is in use after all, it is
    # in used and nothing is guessed. Two holders: two nozzles, there it can be one of them
    ams_only = len(fils) > 1 and sum(t.get("ams") == 0 for t in loaded) < 2
    have = [t for t in loaded if t.get("type") and not (ams_only and t.get("ams") == 0)]
    if len(fils) == 1 and len(used) == 1:       # one filament and one slot in use: that is the one, whatever its colour
        return {next(iter(used)): fils[0][2]}
    out = {}
    for typ, color, g in fils:
        hit = [t["name"] for t in have if t["type"].upper() == typ.upper() and t.get("color") == color]
        if len(hit) > 1:
            hit = [n for n in hit if n in used]
        if len(hit) != 1 or hit[0] in out:
            return {}
        out[hit[0]] = g
    return out if used <= set(out) else {}      # a slot the file doesn't explain: the colours were assigned differently


def plate_pngs(z, plate) -> tuple:
    """The plate picture of a print file (big, small): what the slicer shows of the plate; (None, None) if there is none."""
    import zipfile
    import zlib

    def png(n: str) -> Optional[bytes]:
        try:
            if z.getinfo(n).file_size > 3 * 1024 * 1024:
                return None
            b = zips.read(z, n)
        except (KeyError, OSError, ValueError, RuntimeError, EOFError, zipfile.BadZipFile, zlib.error):    # ARC-9: damaged file
            return None
        return b if b.startswith(b"\x89PNG") else None
    n = int(plate or 1)
    from . import archive, dye
    first = dye.origin(z)
    if first and archive.path(first):       # a copy PixxelSpool sent with dyed pictures: those of the archived file
        try:
            with zipfile.ZipFile(archive.path(first)) as o:
                return plate_pngs(o, plate)
        except (OSError, zipfile.BadZipFile, ValueError):
            pass
    big = png(f"Metadata/plate_{n}.png")
    if not big and f"Metadata/plate_{n}.gcode" not in z.namelist():     # not a plate of this file: no picture of another plate for one that is
        big = png("Metadata/plate_1.png")
    return big, png(f"Metadata/plate_{n}_small.png") if big else None


def download_print_file(cfg: dict, name: str = "", path: str = "", exact: bool = False):
    """The .3mf of a print from the printer (its SD card or USB stick) as a BytesIO: the file at path, else the one
    named name in /cache or / (exact: not one whose name only starts like it). Raises NotYet if it is not there."""
    import io
    f = _ftp(cfg)
    try:
        if not path:
            cands = []
            for d in ("/cache", "/"):
                try:
                    for n in f.nlst(d):
                        base = n.rsplit("/", 1)[-1]
                        if base.lower().endswith(".3mf") and base.startswith(name):
                            same = base in (f"{name}.gcode.3mf", f"{name}.3mf", name)
                            if exact and not same:
                                continue
                            # #187: the A1 lists bare names, the H2C full paths
                            cands.append((same, d == "/cache", n if n.startswith("/") else d.rstrip("/") + "/" + base))
                except ftplib.Error:
                    pass
            if not cands:
                raise NotYet("no print file named %s on the printer" % name)
            cands.sort(reverse=True)
            path = cands[0][2]
        buf = io.BytesIO()

        def take(chunk: bytes) -> None:      # a print file is a few MB; anything far bigger is not one (or not the printer)
            if buf.tell() + len(chunk) > 400 * 1024 * 1024:
                raise ValueError("Print file too large")
            buf.write(chunk)
        try:
            f.retrbinary("RETR " + path, take)
        except ftplib.error_perm as e:
            raise NotYet("%s: %s" % (path, e))
    finally:
        try:
            f.quit()
        except Exception:
            pass
    buf.seek(0)
    buf.path = path         # where it lies on the printer (its real file name)
    return buf


def download_sent(cfg: dict, name: str, path: str = "", **k):
    """The file PixxelSpool sent to this path for the print, else (no path, or gone from there) the one named name."""
    if path:
        try:
            return download_print_file(cfg, path=path)
        except NotYet:
            pass
    return download_print_file(cfg, name, **k)


def upload_print_file(cfg: dict, local, name: str, tag: str, mine: Optional[list] = None) -> str:
    """Put a print file onto the printer's SD card (top folder) for printing it; one of that name and size already
    there is taken as it is, another of that name stays and the file gets a name of its own (with tag, a short id of
    the file). mine: sizes of copies PixxelSpool sent before (dye.sent), those may be written over. Returns its path there."""
    size = os.path.getsize(local)
    # the card takes neither these characters nor names of more than 255 bytes, and a line break ends the command
    name = re.sub(r'[\x00-\x1f\x7f/\\:*?"<>|]', "", name)
    stem = name[:-len(".gcode.3mf")] if name.lower().endswith(".gcode.3mf") else name.rsplit(".", 1)[0]
    end = name[len(stem):]
    stem = stem.encode()[:220].decode("utf-8", "ignore").strip() or "print"
    name = stem + end
    own = "%s (%s).gcode.3mf" % (stem, tag)
    f = _ftp(cfg)
    try:
        f.voidcmd("TYPE I")
        try:
            there = {n.rstrip("/").rsplit("/", 1)[-1] for n in f.nlst("/")}
        except ftplib.Error:
            there = {name, own}         # not known: no file of the user's is overwritten
        target = "/" + own              # both names taken: the copy under its own name is renewed
        for alt in (name, own):
            if alt not in there:
                target = "/" + alt
                break
            try:
                have = f.size("/" + alt)
                if have == size:
                    return "/" + alt
                if have in (mine or []):
                    target = "/" + alt
                    break
            except ftplib.Error:
                pass
        conn = f.transfercmd("STOR " + target)
        try:
            with open(local, "rb") as src:
                while True:
                    chunk = src.read(256 * 1024)
                    if not chunk:
                        break
                    conn.sendall(chunk)
            try:
                conn.settimeout(10)
                conn.unwrap()       # some printers never answer the TLS shutdown: the file is complete anyway
            except (OSError, ValueError):
                pass
        finally:
            conn.close()
        f.voidresp()
        return target
    finally:
        try:
            f.quit()
        except Exception:
            pass


# folders on the SD card without print files (camera, logs): not searched
_NO_PRINT_DIRS = {"timelapse", "ipcam", "logger", "log", "logs", "image", "images", "recorder", "corelogger", "fwupdate",
                  "verify_job", "lost+found"}


def list_print_files(cfg: dict) -> list:
    """Paths of all print files (.3mf) on the printer's SD card or USB stick, up to three folders deep."""
    f = _ftp(cfg)
    out: list = []
    seen: set = set()

    def walk(d: str, depth: int) -> None:
        try:
            names = f.nlst(d)
        except ftplib.Error:
            return
        for n in names:
            base = n.rstrip("/").rsplit("/", 1)[-1]
            path = n if n.startswith("/") else d.rstrip("/") + "/" + base      # #187: bare names or full paths
            if base in ("", ".", "..") or path in seen or len(seen) > 5000:
                continue
            seen.add(path)
            if base.lower().endswith(".3mf"):
                out.append(path)
            elif "." not in base and depth < 3 and base.lower() not in _NO_PRINT_DIRS:
                walk(path, depth + 1)
    try:
        walk("/", 0)
    finally:
        try:
            f.quit()
        except Exception:
            pass
    return out


def _file_key(s: str) -> str:
    """A file or job name to compare: no folder, no extension, case and separators ignored."""
    s = str(s or "").rsplit("/", 1)[-1].lower()
    for ext in (".gcode.3mf", ".3mf", ".gcode"):
        if s.endswith(ext):
            s = s[:-len(ext)]
            break
    return re.sub(r"[\s_\-.]+", " ", s).strip()


def match_print_file(files: list, *names: str) -> Optional[str]:
    """The print file among files (paths) that belongs to a print with these names (its file and job name): the same
    name, else one that has more in its name, else one whose name the job name starts with (e.g. "… Plate 1")."""
    keys: dict = {}
    for p in files:
        keys.setdefault(_file_key(p), []).append(p)
    pick = lambda ps: sorted(ps, key=lambda p: ("/cache/" in p, p))[0]      # a kept file before a cached copy
    wanted = [k for k in dict.fromkeys(_file_key(n) for n in names if n) if k]
    for k in wanted:
        if k in keys:
            return pick(keys[k])
    for k in wanted:
        c = [key for key in keys if key.startswith(k + " ")] if len(k) >= 6 else []
        if c:
            return pick(keys[min(c, key=len)])
    for k in wanted:
        c = [key for key in keys if len(key) >= 6 and k.startswith(key + " ")]
        if c:
            return pick(keys[max(c, key=len)])
    return None


def plate_of(name: str) -> int:
    """The plate a job name ends with ("… Plate 2", "…_Platte 1"), 0 if none."""
    m = re.search(r"(?:plate|platte|plaque|placa|plaat)[\s_]*(\d+)\s*$", str(name or ""), re.I)
    return int(m.group(1)) if m else 0


def print_file_plates(cfg: dict, path: str) -> list:
    """The plates sliced in a print file on the printer: plate, grams, minutes and its picture (big, small)."""
    import zipfile
    import xml.etree.ElementTree as ET
    z = zipfile.ZipFile(download_print_file(cfg, path=path))
    try:
        if z.getinfo("Metadata/slice_info.config").file_size > 5 * 1024 * 1024:
            return []
        root = ET.fromstring(zips.read(z, "Metadata/slice_info.config"))
    except (KeyError, ET.ParseError):
        return []
    out = []
    for p in root.findall("plate"):
        meta = {m.get("key"): m.get("value") for m in p.findall("metadata")}
        if not str(meta.get("index") or "").isdigit():
            continue
        grams = bambu._f(meta.get("weight")) or sum(_used_g(x) for x in p.findall("filament"))
        sec = bambu._f(meta.get("prediction"))
        out.append({"plate": int(meta["index"]), "grams": grams or 0.0, "minutes": sec / 60 if sec else None,
                    "png": plate_pngs(z, int(meta["index"]))})
    return out


# words that say nothing about what was printed
_NO_WORDS = {"stl", "gcode", "3mf", "plate", "platte", "plaque", "placa", "plaat", "test", "final", "druck", "print", "copy",
             "kopie", "and", "und", "the", "for", "mit", "with", "h2c", "h2d", "h2s", "x1c", "p1s", "p1p", "a1", "pla", "petg",
             "basic", "matte", "silk", "obj", "model", "version", "new", "neu"}


def _words(s: str) -> set:
    s = _file_key(s).translate(str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss"}))
    return {w for w in re.split(r"[^a-z0-9]+", s) if len(w) >= 3 and w not in _NO_WORDS and not w.isdigit()}


def match_by_content(plates: dict, name: str, grams: float, minutes: Optional[float] = None) -> Optional[tuple]:
    """(path, plate) of the print file whose plate used as much filament as the print (and took as long, if known)
    and shares a word with the print's name. None when nothing fits or two files fit equally well."""
    if not grams or grams < 1:
        return None
    tol, want = max(0.6, 0.04 * grams), _words(name)
    cands = []
    for path, ps in plates.items():
        for pl in ps:
            if not pl["png"][0] or abs(pl["grams"] - grams) > tol:
                continue
            if minutes and pl["minutes"] and abs(pl["minutes"] - minutes) > max(3.0, 0.05 * minutes):
                continue
            cands.append((len(want & _words(path)), -abs(pl["grams"] - grams), path, pl["plate"]))
    cands.sort(reverse=True)
    if not cands or cands[0][0] < 1:
        return None
    if len(cands) > 1 and cands[1][:2] == cands[0][:2] and cands[1][2] != cands[0][2]:
        return None             # two files fit equally well: rather no picture than a wrong one
    return cands[0][2], cands[0][3]


def sliced_plate(z) -> int:
    """The plate of a print file that was sliced on its own (the only one in slice_info), else 1."""
    import xml.etree.ElementTree as ET
    try:
        if z.getinfo("Metadata/slice_info.config").file_size <= 5 * 1024 * 1024:
            ps = ET.fromstring(zips.read(z, "Metadata/slice_info.config")).findall("plate")
            idx = [m.get("value") for p in ps for m in p.findall("metadata") if m.get("key") == "index"]
            if len(ps) == 1 and idx and str(idx[0]).isdigit():
                return int(idx[0])
    except (KeyError, ET.ParseError):
        pass
    return 1


def real_plate(z, plate: int, jb: Optional[dict] = None, sent: int = 0, unsure: Optional[int] = None) -> int:
    """The plate that is printed. Not every printer names it (the A1 does not; bambu.job() then says 1): the only plate sliced
    in the file, the one PixxelSpool started (sent), the one in the G-code's path or the job's name, else the one that
    takes as long as the printer says. jb: the job, None = only what the file says.
    unsure: returned instead of a guess when nothing tells."""
    import xml.etree.ElementTree as ET
    ps: dict = {}
    try:
        if z.getinfo("Metadata/slice_info.config").file_size <= 5 * 1024 * 1024:
            for p in ET.fromstring(zips.read(z, "Metadata/slice_info.config")).findall("plate"):
                meta = {m.get("key"): m.get("value") for m in p.findall("metadata")}
                if str(meta.get("index") or "").isdigit():
                    ps[int(meta["index"])] = (bambu._f(meta.get("prediction")) or 0) / 60
    except (KeyError, ET.ParseError):
        pass
    if len(ps) == 1:
        return next(iter(ps))
    if not jb or jb.get("plate_known"):
        return plate
    m = re.search(r"plate_(\d+)\.gcode", str(jb.get("file") or ""))
    for n in (sent, int(m.group(1)) if m else 0, plate_of(jb.get("name"))):
        if n and n in ps:
            return n
    if jb.get("remaining_min") and (jb.get("progress") or 0) <= 2:
        near = [n for n, t in ps.items() if t and same_time(jb["remaining_min"], t)]
        if len(near) == 1:
            return near[0]
    return plate if unsure is None else unsure


def job_weights(cfg: dict, name: str, plate: int, mapping: list, early: bool = False, loaded: Optional[list] = None,
                used: Optional[set] = None, info: Optional[dict] = None, jb: Optional[dict] = None, sent: int = 0, path: str = "") -> dict:
    """Grams per AMS slot for the running print, read from the .3mf on the printer (its SD card or USB stick).
    Raises NotYet while the file or the slot mapping is missing (a cloud print is still downloading at the start).
    loaded, used: stand in for a mapping the printer doesn't report, see guess_slots().
    info: takes "minutes", the duration of the print according to the file, and "fils": per slot the filaments of the
    file printed from it, [[id, "#RRGGBB"]] – the colour sliced with, which need not be the one in the slot, and
    "plate", the plate that is printed ("sure": 0 when that is a guess). jb, sent: see real_plate(). path: see download_sent()."""
    import zipfile
    import xml.etree.ElementTree as ET
    if not name:
        return {}
    buf = download_sent(cfg, name, path)
    z = zipfile.ZipFile(buf)
    if z.getinfo("Metadata/slice_info.config").file_size > 5 * 1024 * 1024:     # a few KB normally: no zip bomb
        raise ValueError("Print file not readable")
    sure = real_plate(z, plate, jb, sent, unsure=0)
    plate = sure or plate
    if info is not None:
        info["plate"], info["sure"] = plate, sure
        info["png"] = plate_pngs(z, plate)
        info["data"] = buf          # for the print archive
    root = ET.fromstring(zips.read(z, "Metadata/slice_info.config"))
    plates = root.findall("plate")
    pl = next((p for p in plates if any(m.get("key") == "index" and m.get("value") == str(plate) for m in p.findall("metadata"))),
              plates[0] if plates else None)
    if pl is None:
        return {}
    if info is not None:
        sec = next((bambu._f(m.get("value")) for m in pl.findall("metadata") if m.get("key") == "prediction"), None)
        info["minutes"] = sec / 60 if sec else None
    fils = pl.findall("filament")
    if fils and not mapping and early:      # while preparing; a printer without AMS may never report one
        raise NotYet("printer has not reported the slot mapping yet")
    if not mapping:
        need = [((fe.get("type") or "").strip(), (fe.get("color") or "").lstrip("#")[:6].upper(), round(_used_g(fe), 2))
                for fe in fils]
        need = [x for x in need if x[2] > 0]
        out = guess_slots(need, loaded or [], used or set()) if need else {}
        if need and not out:
            raise NotYet("printer does not report the slot mapping and the loaded filaments do not tell")
        one = [fe for fe in fils if _used_g(fe) > 0]
        if info is not None and len(one) == 1 and len(out) == 1:      # several: their colours are those of the slots
            info["fils"] = {next(iter(out)): [_fil_color(one[0])]}
        return out
    out = {}
    for i, fe in enumerate(fils):
        fid = int(fe.get("id") or 0)
        if len(mapping) == len(fils):
            m = mapping[i]
        elif 0 < fid <= len(mapping):
            m = mapping[fid - 1]
        else:
            continue
        try:
            m = int(m)
        except (TypeError, ValueError):
            continue
        g = _used_g(fe)
        if m < 0 or m == 65535 or g <= 0:
            continue
        slot = bambu._map_name(m)
        out[slot] = round(out.get(slot, 0) + g, 2)
        if info is not None:
            info.setdefault("fils", {}).setdefault(slot, []).append(_fil_color(fe))
    return out


def _used_g(fe) -> float:
    """The grams of a filament in slice_info, also written with a decimal comma."""
    return bambu._f((fe.get("used_g") or "0").replace(",", "."), 0.0)


def _fil_color(fe) -> list:
    return [int(bambu._f(fe.get("id")) or 0), "#" + (fe.get("color") or "").lstrip("#")[:6].upper()]
