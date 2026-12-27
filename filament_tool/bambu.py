"""Direct connection to the Bambu Lab printer on the local network (MQTT over TLS, port 8883). Reads the state;
the only thing it changes on the printer so far is the chamber light (more controls are planned).

Access: IP address, serial number and LAN access code (shown on the printer's display), stored in
data/bambu.json (owner-readable only); the access code is never sent to the UI.

The printer publishes its state as JSON on device/<serial>/report. Some models only send changes, so everything
is merged into one full state (lists of objects are merged by their "id").
"""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import logging
import math
import os
import re
import socket
import sqlite3
import ssl
import threading
import time
from typing import Callable, Optional

from . import db, jsonfile, printercerts

log = logging.getLogger("bambu")
CONFIG = db.DATA_DIR / "bambu.json"
PORT = 8883
USER = "bblp"
PUSHALL = {"pushing": {"sequence_id": "0", "command": "pushall", "version": 1, "push_target": 1}}
VERSION = {"info": {"sequence_id": "0", "command": "get_version"}}        # asks for the firmware (firmware.py), changes nothing
REPORT_MAX = 2 * 1024 * 1024      # bytes of one message of a printer, and of all it has said together (a full report has some 20 KB)
PUSHALL_EVERY = 300   # seconds: request the full state every now and then


# ---------------------------------------------------------------- configuration
# data/bambu.json: {"printers": [{"id", "name", "ip", "serial", "code", "on"}, ...]}
# Up to 1.18 the file held a single printer ({"ip", "serial", "code"}); it is read as printer "p1".

# first characters of the serial number -> model (used as the default name)
MODELS = {"00M": "X1 Carbon", "00W": "X1", "03W": "X1E", "01S": "P1P", "01P": "P1S", "030": "A1 mini", "039": "A1",
          "094": "H2D", "31B": "H2C", "093": "H2S", "239": "H2D Pro", "32X": "H3C", "331": "P3C", "20P": "X2D", "22E": "P2S",
          "26A": "A2L"}      # wiki.bambulab.com/en/general/find-sn
_cfg_lock = threading.Lock()


def reply_of(data: dict) -> Optional[tuple]:
    """The answer to a command in a message of the printer: (its running number, result, reason, data). It is in "print", or
    in "xcam" / "camera" / "system" for those of the camera and the accessories. (The list of flow dynamics profiles comes
    without a result, its data is kept for request().)"""
    pr = next((data[k] for k in ("print", "xcam", "camera", "system") if isinstance(data.get(k), dict)
               and (data[k].get("result") or data[k].get("command") == "extrusion_cali_get")), None)
    if pr is None or pr.get("command") in (None, "push_status"):
        return None
    says = json.dumps({k: v for k, v in pr.items() if k not in ("command", "sequence_id", "result")})[:300]
    return (str(pr.get("sequence_id", "")), str(pr.get("result") or "SUCCESS").upper(), str(pr.get("reason") or says)[:300],
            pr if pr["command"] in ("extrusion_cali_get", "get_auto_nozzle_mapping") else None)


def state_in(data: dict) -> dict:
    """A message of the printer without what is only the answer to a command: it repeats the command, so an error just cleared
    or a file it refused would look like its state. The start of a print (also from Bambu Studio) says the slots only there."""
    pr = data.get("print") or {}
    if pr.get("command") in (None, "", "push_status") or "result" not in pr:
        return data
    keep = {k: pr[k] for k in ("ams_mapping", "plate_idx", "file") if k in pr} \
        if pr["command"] == "project_file" and not str(pr["result"]).upper().startswith("FAIL") else {}
    both = pr.get("ams_mapping"), pr.get("ams_mapping2")
    if keep and all(isinstance(x, list) for x in both):      # two nozzles: only the second list names the external holders (startcmd.command)
        keep["ams_mapping"] = [y["ams_id"] if x == -1 and isinstance(y, dict) and y.get("ams_id") in (254, 255) and y.get("slot_id") == 0 else x
                               for x, y in itertools.zip_longest(both[0], both[1][:len(both[0])])]
    return {**{k: v for k, v in data.items() if k != "print"}, **({"print": keep} if keep else {})}


def model_name(serial: str) -> str:
    return MODELS.get((serial or "")[:3].upper(), "")


class Offline(ValueError):
    """The printer does not answer at its address: switched off or not in the network. Nothing to repair in PixxelSpool."""


# printer id -> when it was last connected (time). In data/printer_seen.json, so it is still known after a restart
BUSY = ("prepare", "slicing", "running", "pause")       # states of a job (job()) while the printer has something to do
_SEEN = db.DATA_DIR / "printer_seen.json"
_seen_lock = threading.Lock()


def seen(pid: str) -> Optional[int]:
    try:
        return int(jsonfile.load(_SEEN).get(pid) or 0) or None
    except (ValueError, TypeError):
        return None


def _seen_save(pid: str) -> None:
    with _seen_lock:
        try:
            d = {k: v for k, v in jsonfile.load(_SEEN).items() if k != pid and get(k)}
            jsonfile.save(_SEEN, {**d, pid: int(time.time())})
        except OSError as e:
            log.warning("Last contact of printer %s not saved: %s", pid, e)


def _id_ok(pid) -> bool:
    """A printer's number is also a file name: one from a prepared backup must not lead out of the folder."""
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,40}", str(pid or "")))


def _read() -> list:
    out = []
    for p in jsonfile.load(CONFIG).get("printers") or []:
        if isinstance(p, dict) and _id_ok(p.get("id")):
            p.setdefault("on", True)
            p["name"] = (p.get("name") or "").strip() or model_name(p.get("serial") or "") or "Printer"
            out.append(p)
    return out


def _write(printers: list) -> None:
    jsonfile.save(CONFIG, {"printers": printers}, indent=2, sync=True)


def printers() -> list:
    """All configured printers, including the access code (server side only)."""
    return _read()


def get(pid: str) -> Optional[dict]:
    """One complete printer configuration, or None."""
    p = next((p for p in _read() if p["id"] == pid), None)
    return p if p and p.get("ip") and p.get("serial") and p.get("code") else None


def name_of(pid: str) -> str:
    return next((p["name"] for p in _read() if p["id"] == pid), pid or "")


# #169: own picture per printer (data dir, written by api/machines.py), None = the drawn standard printer
IMAGE_DIR = db.DATA_DIR / "printer-images"


def image_version(pid: str) -> Optional[int]:
    """Modification time of the printer's own picture, used as cache key in its URL."""
    try:
        return int((IMAGE_DIR / f"{pid}.img").stat().st_mtime) if _id_ok(pid) else None
    except OSError:
        return None


def public_config() -> dict:
    """For the UI – without access codes."""
    return {"printers": [{"id": p["id"], "name": p["name"], "ip": p.get("ip") or "", "serial": p.get("serial") or "",
                          "has_code": bool(p.get("code")), "on": bool(p.get("on")), "model": model_name(p.get("serial") or ""),
                          "image": image_version(p["id"])}
                         for p in _read()]}


# Every number a printer ever had -> a fingerprint of its serial number. A number is never given to another printer: Home
# Assistant knows the printers by it, and a new one would take over the entities and automations of the one deleted. The
# same printer added again gets its old number back. In a file of its own, because bambu.json goes with the last printer
# and is replaced by a restored backup.
IDS = db.DATA_DIR / "printer_ids.json"


def _mark(serial) -> str:
    return hashlib.sha256(str(serial or "").strip().upper().encode()).hexdigest()[:16]


def remember_ids(more: Optional[dict] = None) -> dict:
    """All numbers ever given, written down with those in use now (more: from a backup). Call it before printers go."""
    was = {k: v for k, v in jsonfile.load(IDS).items() if isinstance(v, str)}
    now = {**{str(k): v for k, v in (more or {}).items() if isinstance(v, str) and _id_ok(k)}, **was, **{str(p["id"]): _mark(p.get("serial")) for p in _read()}}
    if now != was:
        try:
            jsonfile.save(IDS, now, indent=2)
        except OSError as e:        # e.g. no space left: the printer can go all the same
            log.warning("Numbers of the printers not saved: %s", e)
    return now


def _new_id(serial: str) -> str:
    ids, here = remember_ids(), {p["id"] for p in _read()}
    back = [k for k, v in ids.items() if v == _mark(serial) and k not in here]
    # above the highest, never into a gap: that is a printer deleted before the numbers were written down
    return back[-1] if back else f"p{max([int(k[1:]) for k in ids if re.fullmatch(r'p[0-9]{1,9}', k)], default=0) + 1}"


def _clean(ip: str, serial: str, code: str) -> tuple:
    ip = (ip or "").strip()
    serial = (serial or "").strip().upper()
    code = (code or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9.\-]{3,253}", ip):
        raise ValueError("Please enter the printer's IP address, e.g. 192.168.1.50")
    if not re.fullmatch(r"[A-Z0-9]{8,20}", serial):
        raise ValueError("The serial number consists of 8–20 letters and digits (printer › Settings › Device)")
    if not re.fullmatch(r"[A-Za-z0-9]{6,16}", code):
        raise ValueError("The access code has 8 characters (printer › Settings › Network › Access code)")
    return ip, serial, code


def save_printer(pid: Optional[str], name: str, ip: str, serial: str, code: Optional[str], test: bool = True) -> dict:
    """Add (pid None) or change a printer. An empty code keeps the stored one. The connection is tested first.
    Returns {"id", "summary"}."""
    with _cfg_lock:
        cur = _read()
    old = next((p for p in cur if p["id"] == pid), None) if pid else None
    if pid and old is None:
        raise ValueError("Printer not found")
    if old and not code and (ip or "").strip() != old.get("ip"):
        # the stored code only goes to the address it was entered for: whoever changes the address types it again
        raise ValueError("Please enter the access code again for the new address")
    code = code or (old or {}).get("code") or ""
    ip, serial, code = _clean(ip, serial, code)
    if any(p.get("serial") == serial and p["id"] != pid for p in cur):
        raise ValueError("This printer is already set up")
    summary = test_connection(ip, serial, code) if test else {}
    name = (name or "").strip()[:40] or model_name(serial) or "Printer"
    if any(p["name"].lower() == name.lower() and p["id"] != pid for p in cur):
        raise ValueError("Another printer already has this name")
    with _cfg_lock:
        cur = _read()
        if old is not None:
            for p in cur:
                if p["id"] == pid:
                    p.update(name=name, ip=ip, serial=serial, code=code)
        else:
            pid = _new_id(serial)
            cur.append({"id": pid, "name": name, "ip": ip, "serial": serial, "code": code, "on": True})
        _write(cur)
        remember_ids()
    return {"id": pid, "summary": summary}


def set_on(pid: str, on: bool) -> None:
    with _cfg_lock:
        cur = _read()
        for p in cur:
            if p["id"] == pid:
                p["on"] = bool(on)
        _write(cur)


def delete_printer(pid: str) -> None:
    with _cfg_lock:
        remember_ids()
        cur = [p for p in _read() if p["id"] != pid]
        if cur:
            _write(cur)
        else:
            try:
                CONFIG.unlink()
            except FileNotFoundError:
                pass


# ---------------------------------------------------------------- MQTT

def tls() -> ssl.SSLContext:
    """For a connection to a printer: its certificate is signed by itself."""
    ctx = ssl.create_default_context()
    ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
    return ctx


def _client(serial: str, code: str, on_message, on_connect=None, on_disconnect=None):
    import paho.mqtt.client as mqtt
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"pixxelspool-{os.getpid()}-{int(time.time()) % 10000}",
                    protocol=mqtt.MQTTv311)
    c.username_pw_set(USER, code)
    c.tls_set_context(tls())
    c.on_message = on_message
    if on_connect:
        c.on_connect = on_connect
    if on_disconnect:
        c.on_disconnect = on_disconnect
    return c


def read_report(payload: bytes) -> Optional[dict]:
    """A message of the printer, None when it is none. An error here would end paho's receiving thread. NaN and infinite
    numbers count as not said: no browser can read them, the card of the printer would stay away."""
    def number(text: str) -> Optional[float]:
        v = float(text)
        return v if math.isfinite(v) else None
    if len(payload) > REPORT_MAX:
        return None
    try:
        data = json.loads(payload, parse_float=number, parse_constant=lambda _: None)
    except (ValueError, RecursionError):
        return None
    return data if isinstance(data, dict) else None


def _rc_text(rc) -> str:
    v = getattr(rc, "value", rc)
    # paho turns the 4 and 5 of MQTT 3.1.1 into 134 and 135. A printer says 5 to a wrong code; reading needs no developer mode
    return {4: "Wrong access code", 5: "Access code rejected", 134: "Wrong access code",
            135: "Access code rejected"}.get(v, f"Connection refused ({rc})")


def test_connection(ip: str, serial: str, code: str, timeout: float = 12) -> dict:
    """Connect once, request the full state and return a summary. Raises ValueError with a readable message."""
    got: dict = {}
    err: dict = {}
    done = threading.Event()

    def on_connect(c, _u, _f, rc, _p=None):
        if getattr(rc, "is_failure", False) or getattr(rc, "value", rc) != 0:
            err["msg"] = _rc_text(rc)
            done.set()
            return
        c.subscribe(f"device/{serial}/report")
        c.publish(f"device/{serial}/request", json.dumps(PUSHALL))

    def on_message(_c, _u, msg):
        data = read_report(msg.payload)
        if data is None:
            return
        merge(got, data)
        if "print" in got and (got["print"].get("ams") or got["print"].get("gcode_state")):
            done.set()

    c = _client(serial, code, on_message, on_connect)
    try:
        c.connect(ip, PORT, keepalive=30)
    except OSError as e:
        raise ValueError(f"Printer at {ip} not reachable ({e.strerror or e})")
    c.loop_start()
    try:
        if not done.wait(timeout):
            raise ValueError("Connected, but the printer sends no data. Is the serial number correct?")
        if err:
            raise ValueError(err["msg"])
    finally:
        c.loop_stop()
        try:
            c.disconnect()
        except Exception:
            pass
    return summarize(got)


def _tray_replaces(t: dict) -> bool:
    """An AMS tray report that describes the whole slot: an empty slot (only its id) or a complete spool.
    Merging those field by field would keep the previous spool's tray_uuid, so after moving a spool to
    another slot both slots showed the same spool."""
    return set(t) <= {"id", "state"} or "tray_uuid" in t or "tray_type" in t


def merge(dst: dict, src: dict) -> dict:
    """Merge a partial report into the full state. Lists of objects with 'id' are merged per id."""
    for k, v in src.items():
        if isinstance(v, dict) and isinstance(dst.get(k), dict):
            merge(dst[k], v)
        elif (isinstance(v, list) and isinstance(dst.get(k), list) and v and all(isinstance(x, dict) and "id" in x for x in v)
              and all(isinstance(x, dict) and "id" in x for x in dst[k])):
            by_id = {x["id"]: x for x in dst[k]}
            for x in v:
                if x["id"] in by_id and k == "tray" and _tray_replaces(x):
                    by_id[x["id"]].clear()          # new spool or empty slot: drop what the old spool left behind
                    by_id[x["id"]].update(copy.deepcopy(x))
                elif x["id"] in by_id:
                    merge(by_id[x["id"]], x)
                else:
                    dst[k].append(copy.deepcopy(x))
        elif k == "ams" and v == [] and isinstance(dst.get(k), list) and dst[k]:
            pass        # just switched on, the units are not up yet: unplugged ones go in drop_gone()
        else:
            dst[k] = copy.deepcopy(v)
    return dst


def drop_nulls(data: dict) -> None:
    """Before merge(state, data): empty entries among the nozzles, extruders and lights of a report, or some without a number.
    Nothing can be said about them, and one of them would take the whole card of the printer away."""
    pr = data.get("print")
    if not isinstance(pr, dict):
        return
    dev = pr.get("device") if isinstance(pr.get("device"), dict) else {}
    for box, key in ((pr, "lights_report"), (dev.get("extruder"), "info"), (dev.get("nozzle"), "info")):
        if isinstance(box, dict) and isinstance(box.get(key), list):
            kept = [x for x in box[key] if isinstance(x, dict) and x.get("id", 0) is not None]
            if kept or not box[key]:
                box[key] = kept
            else:
                del box[key]        # nothing but empty ones: what was said before stays


GONE_S = 120      # an AMS missing in the reports for so long was unplugged (after the printer was switched on they come up one by one)


def drop_gone(state: dict, data: dict, since: dict) -> None:
    """After merge(state, data): an AMS that was unplugged goes away. Only when a report with the job state lists the AMS units
    without it and its own bit in ams_exist_bits is off, too (AMS 0-3: bit 0-3, AMS HT 128-135: bit 4-11, as in Bambu Studio's
    DevFilaSystem), and again after GONE_S; a report that leaves one of these out removes nothing. since: {unit: missing since}."""
    ams = data["print"].get("ams") if pr_has_state(data) else None
    if not isinstance(ams, dict) or not isinstance(ams.get("ams"), list) or ams.get("ams_exist_bits") in (None, ""):
        return
    try:
        bits = int(str(ams["ams_exist_bits"]), 16)
    except ValueError:
        return
    listed = {str(u.get("id")) for u in ams["ams"] if isinstance(u, dict)}

    def gone(u) -> bool:
        uid = int(_f(u.get("id"), -1)) if isinstance(u, dict) else -1
        bit = uid if 0 <= uid <= 3 else uid - HT_BASE + 4 if HT_BASE <= uid <= HT_BASE + 7 else None
        return bit is not None and str(u.get("id")) not in listed and not bits >> bit & 1
    have, now = state["print"]["ams"], time.time()
    out = {str(u["id"]) for u in have["ams"] if gone(u)}
    for uid in set(since) - out:
        del since[uid]
    have["ams"] = [u for u in have["ams"] if not (gone(u) and now - since.setdefault(str(u["id"]), now) >= GONE_S)]


def drop_hotends(state: dict, data: dict) -> None:
    """After merge(state, data): a hotend that is no longer where it was (H2C: taken out of the rack, or on the nozzle now) is
    missing in the list, its bit in "exist" is off."""
    dev = (data.get("print") or {}).get("device")
    if not isinstance(dev, dict) or not isinstance(dev.get("nozzle"), dict):
        return
    noz = state["print"]["device"]["nozzle"]
    if type(noz.get("exist")) is int and isinstance(noz.get("info"), list):
        noz["info"] = [n for n in noz["info"] if not isinstance(n, dict) or not 0 <= (i := int(_f(n.get("id"), -1))) < 32 or noz["exist"] >> i & 1]


# ---------------------------------------------------------------- interpretation

def _f(v, default=None):
    try:
        v = float(v)
    except (TypeError, ValueError, OverflowError):
        return default
    return v if math.isfinite(v) else default


def _unit_climate(unit: dict) -> tuple:
    """(humidity in %, temperature) of an AMS. An AMS without these sensors (AMS lite) sends 0 for both: None then."""
    return _f(unit.get("humidity_raw")) or None, _f(unit.get("temp")) or None


def _measures(unit: dict, model: str) -> bool:
    """Can this AMS measure how much is left? The AMS lite can't: it reports 100 % for every Bambu spool. It is told by
    its type (lowest 4 bits of "info": 2) or by its printer (an A1 can also have a real AMS, which has climate sensors)."""
    if _unit_climate(unit) != (None, None):
        return True
    try:
        kind = int(str(unit.get("info") or "0"), 16) & 0xF
    except ValueError:
        kind = 0
    return not (kind == 2 or model in AMS_LITE)


def unit_kind(unit: dict, model: str = "") -> str:
    """Which AMS this is: "ams", "pro" (AMS 2 Pro), "lite" or "ht". The lowest 4 bits of "info" name the type (3 seen on
    an H2C with AMS 2 Pro), an AMS HT also shows by its number; without a type its heater or its printer tells."""
    if int(_f(unit.get("id"), 0)) >= HT_BASE:
        return "ht"
    try:
        kind = int(str(unit.get("info") or "0"), 16) & 0xF
    except ValueError:
        kind = 0
    if kind in (3, 4):
        return "pro" if kind == 3 else "ht"
    if kind == 2 or not _measures(unit, model):
        return "lite"
    return "pro" if kind != 1 and isinstance(unit.get("dry_setting"), dict) else "ams"


def trays(state: dict) -> list:
    """AMS slots (and external spools) in one uniform shape."""
    p = state.get("print") or {}
    ams = p.get("ams") or {}
    now = _active(p)
    out = []
    for unit in _units(ams):
        uid = int(_f(unit.get("id"), 0))
        hum_raw, temp = _unit_climate(unit)
        for t in unit.get("tray") or []:
            tid = int(_f(t.get("id"), 0))
            gid = _gid(uid, tid)
            t = t if _present(ams, gid) else {"id": t.get("id")}
            out.append({
                "ams": uid + 1, "slot": tid + 1, "name": _slot_name(uid, tid),
                "tray_uuid": (t.get("tray_uuid") or "").upper(), "tag_uid": t.get("tag_uid") or "",
                "type": t.get("tray_type") or "", "sub": t.get("tray_sub_brands") or "",
                "color": (t.get("tray_color") or "")[:6].upper(), "cols": [c[:6].upper() for c in t.get("cols") or []],
                "material_id": t.get("tray_info_idx") or "", "remain": _f(t.get("remain")),
                "weight": _f(t.get("tray_weight")), "active": str(gid) in now,
                "k": _f(t.get("k")), "cali_idx": int(_f(t.get("cali_idx"), -1)),
                "humidity": int(_f(unit.get("humidity"), 0)) or None,
                "humidity_pct": hum_raw, "temp": temp,
                "dry_time": _f(unit.get("dry_time")),
            })
    for i, ext in enumerate(_ext_trays(p)):
        out.append({
            "ams": 0, "slot": int(_f(ext.get("id"), 254 + i)), "name": _ext_name(ext.get("id"), i),
            "tray_uuid": (ext.get("tray_uuid") or "").upper(), "tag_uid": ext.get("tag_uid") or "",
            "type": ext.get("tray_type") or "", "sub": ext.get("tray_sub_brands") or "",
            "color": (ext.get("tray_color") or "")[:6].upper(), "cols": [],
            "material_id": ext.get("tray_info_idx") or "", "remain": _f(ext.get("remain")),
            "weight": _f(ext.get("tray_weight")), "active": str(ext.get("id")) in now,
            "k": _f(ext.get("k")), "cali_idx": int(_f(ext.get("cali_idx"), -1)),
            "humidity": None, "humidity_pct": None, "temp": None, "dry_time": None,
        })
    return out


EMPTY_UUID = "0" * 32


def _ext_trays(p: dict) -> list:
    """External spool holders: H2 models report them in vir_slot (two holders), older models in vt_tray."""
    vir = [x for x in p.get("vir_slot") or [] if isinstance(x, dict)]
    return vir or ([p["vt_tray"]] if isinstance(p.get("vt_tray"), dict) else [])


def _ext_name(tid, i: int = 0) -> str:
    """Name of an external holder by its id (254, 255), the same names the print file mapping uses (printerfiles.job_weights)."""
    n = int(_f(tid, 254 + i))
    return "External spool 2" if n == 255 else "External spool"


HT_BASE = 128   # AMS HT units report ids 128-135, one slot each; tray_now and the print mapping use that id
_SEQ = itertools.count(int(time.time()) % 100000 * 1000)    # sequence_id of our commands (COD-5)


def _gid(uid: int, tid: int) -> int:
    """Global slot number as tray_now and the print mapping use it: uid * 4 + slot, the unit id for an AMS HT."""
    return uid if uid >= HT_BASE else uid * 4 + tid


def _units(ams: dict) -> list:
    """AMS units in id order: with a Filament Track Switch the H2C reports them in another order (unit 1 first)."""
    return sorted((u for u in ams.get("ams") or [] if isinstance(u, dict)), key=lambda u: _f(u.get("id"), 0))


def _own_power(unit: dict) -> bool:
    """#113: the AMS runs on its own power supply. In the unit's "info" (hex) bits 12-15 are 2 with a power supply of
    its own and 1 when the printer powers it (H2C with AMS 2 Pro, seen by pulling the plug)."""
    try:
        return (int(str(unit.get("info") or "0"), 16) >> 12) & 0xF == 2
    except ValueError:
        return False


def _loaded(p: dict) -> set:
    """Global slot numbers (as strings) whose filament sits in a nozzle now. H2 series: per extruder "snow" =
    (unit << 8) | slot, 0xFFFF none; others: ams.tray_now (255 none)."""
    ext = (((p.get("device") or {}).get("extruder") or {}).get("info")) or []
    out = set()
    for e in ext:
        s = int(_f(e.get("snow"), 0xFFFF) or 0)
        uid, tid = s >> 8, s & 0xFF
        if s != 0xFFFF and uid < 0xFE and tid != 0xFF:
            out.add(str(_gid(uid, tid)))
    if not ext:
        now = str((p.get("ams") or {}).get("tray_now") or "255")
        if now not in ("254", "255"):
            out.add(now)
    return out


def in_nozzle(p: dict) -> dict:
    """{global slot number as string: the extruder (0 right, 1 left) its filament sits in} on printers that say it per nozzle."""
    out = {}
    for e in (((p.get("device") or {}).get("extruder") or {}).get("info")) or []:
        us = _split_slot(int(_f(e.get("snow"), 0xFFFF)))
        if us and us[0] < 254:
            out[str(_gid(*us))] = int(_f(e.get("id"), 0))
    return out


def ext_loaded(p: dict) -> set:
    """Names of the external holders whose filament sits in a nozzle now, printing or not. H2 series: per extruder
    "snow", units 254 and 255 are the holders (seen on an H2C: 65280 = External spool 2 loaded, 65279 nothing);
    others: ams.tray_now 254 (255 none)."""
    ext = (((p.get("device") or {}).get("extruder") or {}).get("info")) or []
    if not ext:
        return {_ext_name(254)} if str((p.get("ams") or {}).get("tray_now") or "") == "254" else set()
    out = set()
    for e in ext:
        s = int(_f(e.get("snow"), 0xFFFF) or 0)
        if s >> 8 in (254, 255) and s & 0xFF != 0xFF:
            out.add(_ext_name(s >> 8))
    one = _ext_trays(p)
    return {_ext_name(one[0].get("id"))} if out and len(one) == 1 else out      # a single holder: whatever number the nozzle names


def _drying(unit: dict):
    """The AMS dries right now (AMS 2 Pro, AMS HT): {"min": minutes left, "temp": °C, "filament": what for}, else None.
    Seen on an H2C: dry_time counts down in minutes, dry_setting holds what was set on the printer."""
    left = _f(unit.get("dry_time"), 0) or 0
    if left <= 0:
        return None
    ds = unit.get("dry_setting") if isinstance(unit.get("dry_setting"), dict) else {}
    t = _f(ds.get("dry_temperature"))
    return {"min": int(left), "temp": t if t and t > 0 else None, "filament": ds.get("dry_filament") or ""}


def dry_units(p: dict) -> list:
    """Every AMS unit for amsdry.py: its number and name, whether it has its own power supply, and the drying running in
    it ("set": the minutes it was set to, when the printer says so)."""
    out = []
    for u in _units(p.get("ams") or {}):
        uid, d = int(_f(u.get("id"), 0)), _drying(u)
        if d:
            hours = _f((u.get("dry_setting") or {}).get("dry_duration")) if isinstance(u.get("dry_setting"), dict) else None
            d = {**d, "filament": str(d["filament"]), "set": hours * 60 if hours and hours > 0 else None}
        out.append({"unit": uid, "name": unit_name(uid), "own": _own_power(u), "drying": d})
    return out


def heating(p: dict) -> bool:
    """The bed or a nozzle is being heated (also without a print): the printer does not stand idle."""
    ext = (((p.get("device") or {}).get("extruder") or {}).get("info")) or []
    tar = [_f(p.get("bed_target_temper"), 0), _f(p.get("nozzle_target_temper"), 0)]
    tar += [int(_f(e.get("temp"), 0)) >> 16 for e in ext if isinstance(e, dict)]
    return any((t or 0) > 0 for t in tar)


def _slot_name(uid: int, tid: int) -> str:
    return f"AMS HT {uid - HT_BASE + 1}" if uid >= HT_BASE else f"AMS {uid + 1} · Slot {tid + 1}"


def unit_name(uid: int) -> str:
    return _slot_name(uid, 0).split(" · ")[0]


def tray_at(p: dict, gid: int) -> dict:
    """The tray of a slot number (_gid; 254/255 the external holders), {} when there is none."""
    if gid >= 254:
        return next((x for x in _ext_trays(p) if int(_f(x.get("id"), -1)) == gid), {})
    uid, tid = (gid, 0) if gid >= HT_BASE else (gid // 4, gid % 4)
    return next((t for u in _units(p.get("ams") or {}) if int(_f(u.get("id"), -1)) == uid
                 for t in u.get("tray") or [] if int(_f(t.get("id"), -1)) == tid), {})


def nozzle_dia(p: dict) -> str:
    """The nozzle diameter as the printer's commands write it: "0.4"."""
    d = _f(p.get("nozzle_diameter"), 0.4) or 0.4
    return f"{d:g}"


def one_nozzle(p: dict) -> bool:
    """A printer with one nozzle: the flow dynamics profiles of H2 series printers belong to a nozzle and extruder each."""
    return len(((p.get("device") or {}).get("extruder") or {}).get("info") or []) <= 1 and not _fun_bit(p, 60)      # bit 60: a rack of nozzles


def _split_slot(v: int):
    """#134: H2 models (always in the nozzle info, with a Filament Track Switch also in the print mapping) name a slot
    as (unit id << 8) + slot, e.g. 258 = unit 1, slot 2. Returns (unit, slot), or None for "nothing"."""
    hi, lo = v >> 8, v & 0xFF
    if v < 0 or hi == 0xFF or lo == 0xFF:      # 65535 and 65279 (0xFEFF): nothing loaded
        return None
    return hi, lo


def _map_name(m: int) -> str:
    """Slot name for a value of the print mapping (0-15 AMS, 128-135 AMS HT, 254/255 external holders, or from 256 on
    (unit << 8) + slot, see _split_slot)."""
    if m in (254, 255):
        return _ext_name(m)
    if m >> 8 == 255 and m & 0xFF != 0xFF:      # 65280: the left external holder of an H2
        return _ext_name(255)
    if m >= 256:
        us = _split_slot(m)
        if us is None:
            return ""
        u, t = us
        return _ext_name(u) if u == 254 else _slot_name(u, t)
    return _slot_name(m, 0) if m >= HT_BASE else _slot_name(m // 4, m % 4)


def _active(p: dict) -> set:
    """Global ids (as strings, see _gid) of the slots feeding a nozzle right now, with two nozzles the one in use (the other
    one keeps its filament meanwhile). H2 models report this per nozzle (extruder info "snow"); their tray_now then only holds the slot number without the unit (#134: with a Filament
    Track Switch tray_now "2" meant unit 1, slot 2). Other models: tray_now."""
    dev = (p.get("device") or {}).get("extruder") or {}
    ext, cur = dev.get("info") or [], dev.get("state")
    if len(ext) > 1 and isinstance(cur, int):      # bits 4-7: the extruder in use, as in Bambu Studio
        ext = [e for e in ext if isinstance(e, dict) and e.get("id") == cur >> 4 & 15 and "snow" in e] or ext
        p = {**p, "device": {"extruder": {"info": ext}}}
    snow = [e.get("snow") for e in ext if isinstance(e, dict) and isinstance(e.get("snow"), (int, float))]
    if not snow:
        return {str((p.get("ams") or {}).get("tray_now", ""))}
    # external holders, too: their tray_now is 255 also when nothing is loaded
    pulled = ext_loaded(p)
    out = {str(x.get("id")) for x in _ext_trays(p) if _ext_name(x.get("id")) in pulled}
    for v in snow:
        us = _split_slot(int(v))
        if us and us[0] not in (254, 255):
            out.add(str(_gid(*us)))
    return out


FEED_STEPS = {2: "The nozzle heats up", 3: "The filament is cut", 4: "The filament is pulled back", 5: "The filament is pushed in", 6: "The filament is pushed in",
              7: "The nozzle is flushed", 9: "The nozzle heats up"}      # ams_status, its lower byte (as in Bambu Studio; 9 seen on an H2C)


def feeding(p: dict) -> Optional[dict]:
    """Filament being loaded or unloaded without a print, started here, in Bambu Studio or at the printer: {"load": True or False,
    "slot": its slot ("": not known), "step"}. While printing it belongs to the print: None."""
    st = int(_f(p.get("ams_status"), 0) or 0)
    if st >> 8 != 1 or str(p.get("gcode_state") or "").lower() in BUSY:
        return None
    dev = (p.get("device") or {}).get("extruder") or {}
    ext = [e for e in dev.get("info") or [] if isinstance(e, dict) and isinstance(e.get("star"), (int, float))]
    if ext:      # two nozzles: the one whose slot changes, else the one in use
        now = int(_f(dev.get("state"), 0) or 0) >> 4 & 15
        e = next((e for e in ext if e.get("snow") != e["star"]), None) or next((e for e in ext if e.get("id") == now), ext[0])
        to, now = (int(_f(e.get(k), 65535)) for k in ("star", "snow"))
    else:
        to, now = (int(_f((p.get("ams") or {}).get(k), 255)) for k in ("tray_tar", "tray_now"))
        to, now = (65535 if x == 255 else x for x in (to, now))
    none = lambda x: x & 255 == 255       # 65535, 65279 and, as the target while it unloads, 255 (H2C); 65280 is an external holder (_map_name)
    x = now if none(to) else to
    return {"load": not none(to), "slot": "" if none(x) else _map_name(x), "step": FEED_STEPS.get(st & 255, "")}


def _present(ams: dict, gid: int) -> bool:
    """Does the printer report a spool in this AMS slot? tray_exist_bits is a hex bit mask (bit = uid * 4 + slot);
    without it every slot counts as present."""
    bits, units = ams.get("tray_exist_bits"), ams.get("ams_exist_bits")
    if gid >= HT_BASE:      # the bit mask only covers the 4-slot units: an AMS HT slot counts by its tray data
        return True
    if units not in (None, "") and not _bit(units, gid // 4):
        return True         # this AMS is not up (yet): the mask says nothing about its slots, see drop_gone()
    try:
        return bool(int(str(bits), 16) >> gid & 1) if bits not in (None, "") else True
    except ValueError:
        return True


def _bit(mask, gid: int) -> bool:
    try:
        return bool(int(str(mask), 16) >> gid & 1) if mask not in (None, "") else False
    except ValueError:
        return False


def ha_trays(state: dict, model: str = "") -> list:
    """Slots in the same shape as homeassistant.fetch_trays, so stock sync and display stay the same."""
    p = state.get("print") or {}
    ams = p.get("ams") or {}
    now, noz = _active(p), in_nozzle(p)
    out = []

    def one(t: dict, name: str, gid: str, unit: Optional[dict] = None, ams_no: int = 0) -> dict:
        """One AMS tray or external spool as a slot dict."""
        uuid = (t.get("tray_uuid") or "").upper()
        typ = t.get("tray_type") or ""
        sub = t.get("tray_sub_brands") or ""
        label = ("Bambu " + sub if sub and uuid and uuid != EMPTY_UUID else sub or typ) or "Empty"
        remain = t.get("remain")
        d = {
            "entity": f"bambu:{gid}", "name": name,
            "tray_uuid": uuid if uuid and uuid != EMPTY_UUID else None,
            "remain": remain if isinstance(remain, (int, float)) and uuid and uuid != EMPTY_UUID else -1,
            "active": gid in now, "type": typ or "Empty",
            "color": "#" + (t.get("tray_color") or "00000000").upper(),
            # "ams" (unit number, 0 = external) and "material_id" as in trays(): the print check needs them for the AMS backup
            "ams": ams_no, "filament_id": t.get("tray_info_idx") or "", "material_id": t.get("tray_info_idx") or "",
            "tag_uid": t.get("tag_uid") or "",
            "tray_weight": t.get("tray_weight") or 0, "label": label, "state": label,
            # flow dynamics: the K value in use and the printer's profile for it (-1: the filament's default), kvalues.py
            "k": _f(t.get("k")), "cali_idx": int(_f(t.get("cali_idx"), -1)),
        }
        if unit is not None:
            hum, temp = _unit_climate(unit)
            d.update(humidity=hum, humidity_level=int(_f(unit.get("humidity"), 0)) or None,
                     ams_temp=temp, own_power=_own_power(unit), drying=_drying(unit),
                     can_dry=_can_dry(p, unit), loaded=gid in _loaded(p), noz=noz.get(gid), measures=_measures(unit, model),
                     kind=unit_kind(unit, model))
            if not d["measures"]:
                d["remain"] = -1        # an AMS lite says 100 % whatever is left: not known
        return d

    pulled = ext_loaded(p)
    for i, ext in enumerate(_ext_trays(p)):
        out.append(one(ext, _ext_name(ext.get("id"), i), str(ext.get("id", 254 + i))))
        out[-1]["loaded"] = out[-1]["name"] in pulled       # a PixxelScale there: the printer pulls on the spool
    for unit in _units(ams):
        uid = int(_f(unit.get("id"), 0))
        for t in unit.get("tray") or []:
            tid = int(_f(t.get("id"), 0))
            gid = _gid(uid, tid)
            present = _present(ams, gid)
            if not present:
                t = {"id": t.get("id")}
            d = one(t, _slot_name(uid, tid), str(gid), unit, uid + 1)
            # the AMS reports a spool here (bit mask), but no material is set for it (no Bambu tag, not set on the
            # printer): occupied, not empty. Without the bit mask nothing is known about it.
            d["occupied"] = present if ams.get("tray_exist_bits") not in (None, "") and gid < HT_BASE else None
            # DRU-3: the AMS is still reading this slot's tag: not yet known whether it is a Bambu spool
            d["reading"] = present and gid < HT_BASE and _bit(ams.get("tray_reading_bits"), gid)
            if d["occupied"] and d["type"] == "Empty" and not d["tray_uuid"]:
                d.update(type="", label="", state="")
            out.append(d)
    return out


def job(state: dict) -> dict:
    p = state.get("print") or {}
    st, pct, left = (p.get("gcode_state") or "").lower(), _f(p.get("mc_percent")), _f(p.get("mc_remaining_time"))
    pct = pct if pct is None else min(100.0, max(0.0, pct))
    left = None if left is not None and left < 0 else left      # "-1 h -1 min left"
    if pct and st in ("prepare", "slicing"):       # it may still be that of the print before
        pct = 0.0
    return {
        "state": st,          # idle, prepare, running, pause, finish, failed
        "progress": pct,
        "remaining_min": left or (None if st in BUSY and (pct or 0) < 99 else left),       # 0 long before the end: not known yet, it does not end now
        "layer": _f(p.get("layer_num")), "layers": _f(p.get("total_layer_num")),
        "name": p.get("subtask_name") or "", "file": p.get("gcode_file") or "",
        "errors": len(p.get("hms") or []), "print_error": p.get("print_error") or 0,
        "task": _task_id(p), "plate": int(_f(p.get("plate_idx"), 1) or 1), "plate_known": bool(_f(p.get("plate_idx"))),
        "mapping": [m for m in _mapping(p) if isinstance(m, (int, float))],
        "slots": [_map_name(int(m)) for m in _mapping(p) if isinstance(m, (int, float)) and int(m) >= 0 and int(m) != 65535],
        "two_d": two_d(p), "calibration": calibrates(p),
        "at_module": two_d(p) and (st in BUSY or module_on(p)),       # not once the module is off: its last job is named until the next print
        "skipped": len(p["s_obj"]) if isinstance(p.get("s_obj"), list) else 0,    # objects skipped on the printer
    }


def calibrates(p: dict) -> bool:
    """A calibration started in PixxelSpool, Bambu Studio or at the printer: it runs as a job of its own file, but is no print."""
    return any("auto_cali_for_user" in str(p.get(k) or "") for k in ("gcode_file", "subtask_name"))


def two_d(p: dict) -> bool:
    """A laser, cutting or drawing job of the H2 series (its file lies in Metadata2D), or the printer's own one that puts
    the module on or takes it off: it uses no filament. While a job is prepared its file is still the one of the job
    before: then the module on the toolhead tells."""
    files = [str(p.get(k) or "") for k in ("gcode_file", "file")]
    return any("/Metadata2D/" in f for f in files) or _has_tool(p) and any(_MODULE_JOB.search(f) for f in [*files, str(p.get("subtask_name") or "")]) \
        or module_on(p) and not _f(p.get("total_layer_num"))


_MODULE_JOB = re.compile(r"(?:^|/)(?:cutter|laser|pen|plotter)_(?:un)?mount\.gcode$")


def _has_tool(p: dict) -> bool:
    """A printer that can carry such a module at all: elsewhere "laser_mount.gcode" is a mount somebody prints."""
    return isinstance(p.get("device"), dict) and isinstance(p["device"].get("ext_tool"), dict)


def module_on(p: dict) -> bool:
    """The laser or cutting module sits on the toolhead (device.type: 1 prints, 2 laser, 4 cuts): nothing is printed then."""
    dev = p.get("device") if isinstance(p.get("device"), dict) else {}
    tool = dev.get("ext_tool") if isinstance(dev.get("ext_tool"), dict) else {}
    return _f(dev.get("type")) in (2, 4) and _f(tool.get("mount")) == 1


def module_there(t) -> bool:
    """That module sits on this printer (BambuThread), or it is being put on or taken off right now."""
    p = t.snapshot().get("print") or {} if t else {}
    return module_on(p) or two_d(p) and job({"print": p})["state"] in BUSY


def pr_has_state(data) -> bool:
    """A report that carries the job state (a full report, or a change of the state)."""
    return isinstance(data, dict) and isinstance(data.get("print"), dict) and bool(data["print"].get("gcode_state"))


_odd_states: set = set()     # (printer id, gcode_state) already logged as neither busy nor startable


def startable(t) -> bool:
    """The printer's job state is known from this connection and lets a new print (or a move) start: idle, finished
    or failed. An empty or unknown state, or one kept from before a reconnect, does not."""
    if not (bool(t) and t.state.get("status") == "connected" and bool(getattr(t, "fresh", False))):
        return False
    st = job(t.snapshot())["state"]
    if st in ("idle", "finish", "failed"):
        return True
    key = (getattr(t, "pid", ""), st)
    if st and st not in BUSY and key not in _odd_states:
        _odd_states.add(key)     # a state this firmware reports that we do not know: once per printer and state
        log.info("Printer %s reports the job state %r: not taken as free", key[0], st)
    return False


def _mapping(p: dict) -> list:
    """#187: the A1 (and other models without the H2's Filament Track Switch) report only ams_mapping (-1 = unused).
    A single external holder is 254 in one protocol and 255 in the other, whatever number it reports itself: always its own here
    (with two nozzles there are two, one of them may only not be reported yet)."""
    m, one = p.get("mapping") or p.get("ams_mapping") or [], _ext_trays(p)
    if not p.get("mapping") and isinstance(m, list) and all(x == -1 for x in m):       # says nothing: as if it were not there
        return []
    if len(one) != 1 or not isinstance(m, list) or not one_nozzle(p):
        return m
    return [int(_f(one[0].get("id"), 254)) if isinstance(x, (int, float)) and _map_name(int(x)).startswith("External") else x for x in m]


def _bare(name) -> str:
    """The name of a print without the ending of its file: switched on again in the middle of a print, the A1 calls it
    "x.gcode.3mf" that was "x" before."""
    return re.sub(r"((\.gcode)?\.3mf)+$", "", str(name or ""), flags=re.I) or str(name or "")


def _task_id(p: dict) -> str:
    """Id of the print job. #189: a print started on the printer itself (or from its SD card) reports subtask and task id
    "0" for every print; then the job id (if any) and the file name tell the prints apart."""
    t = next((str(v) for v in (p.get("subtask_id"), p.get("task_id")) if v not in (None, "", 0, "0")), "")
    if t or not p.get("subtask_name"):
        return t
    jid = p.get("job_id")
    return f"local:{jid if jid not in (None, '', 0, '0') else ''}:{_bare(p['subtask_name'])}"


def _other_print(old: tuple, new: tuple) -> bool:
    """(task id, name) of two reports of a running print: do they belong to different prints? The id may arrive in steps while
    a print starts (none, the name only, then the real one): that is still the same one."""
    if not old[0] or not new[0] or old[0] == new[0]:
        return False
    local = [t.startswith("local:") for t, _ in (old, new)]
    if _bare(old[1]) != _bare(new[1]) or not any(local):
        return True
    return all(local) and not any(t.startswith("local::") for t, _ in (old, new))


def kept_print(pid: str, jb: dict) -> tuple:
    """(ams_mapping, plate, path of the file PixxelSpool sent) of the print a printer reports first after a restart, as the watcher stored
    them (watcher._save_seats): the A1 says its slots only at the start of a print, its plate never. ([], 0, "") when it is not that
    print: less far than it was then."""
    try:
        with db.session() as conn:
            r = conn.execute("SELECT log, slots, plate, file FROM seats WHERE printer = ? AND task = ?", (pid, jb["task"])).fetchone()
        at, *kept = (json.loads(r["log"] or "[]"), json.loads(r["slots"] or "[]"), r["plate"] or 0, r["file"] or "") if r else ([], [], 0, "")
    except (sqlite3.Error, ValueError):
        return [], 0, ""
    return tuple(kept) if jb["state"] in ("finish", "failed") or not at or at[-1][1] <= (jb["progress"] or 0) + 1 else ([], 0, "")


def runs_again(task: str, was: float, now: float, gap: float) -> bool:
    """The printer was out of reach for so many seconds and is far less along (percent) in a print without an id of its own: the
    same file runs once more, the end of the one before was not seen."""
    return task.startswith("local:") and gap > 90 and now < was - 5


STATE_TEXT = {"idle": "Ready", "prepare": "Preparing", "slicing": "Preparing", "running": "Printing", "pause": "Paused",
            "finish": "Finished", "failed": "Failed", "init": "Starting", "offline": "Offline"}


def _temp(v):
    """H2 models pack current and target value into one number: (target << 16) | current."""
    try:
        v = int(v)
    except (TypeError, ValueError):
        return None, None
    return v & 0xFFFF, v >> 16


# air duct mode of the H2 series (device.airduct.modeCur), names as in Bambu Studio
AIR_MODES = {0: "Cooling", 1: "Heating", 2: "Exhaust", 3: "Full cooling"}


def printer_view(state: dict, printer: str = "") -> dict:
    """Compact status for the printer card (including the hotend rack on the H2C). printer: the model by serial number."""
    p = state.get("print") or {}
    dev = p.get("device") or {}
    jb = job(state)
    ext = ((dev.get("extruder") or {}).get("info")) or []
    noz = ((dev.get("nozzle") or {}).get("info")) or []
    rack_ids = sorted(int(n.get("id", -1)) for n in noz if int(n.get("id", -1)) >= 16)
    has_rack = bool(rack_ids)
    # the serial number knows it; what it reports is only a guess (an H2C without its rack looks like an H2D)
    model = printer or ("H2C" if has_rack else "H2D" if len(ext) > 1 else "")
    temps = []
    if ext:
        # H2 series: extruder 0 is the right nozzle, 1 the left one; show left first
        for e in sorted(ext, key=lambda e: -int(e.get("id", 0))):
            cur, tar = _temp(e.get("temp"))
            if cur is not None:
                label = ("Nozzle R" if int(e.get("id", 0)) == 0 else "Nozzle L") if len(ext) > 1 else "Nozzle"
                temps.append({"label": label, "cur": cur, "tar": tar})
    else:
        temps.append({"label": "Nozzle", "cur": _f(p.get("nozzle_temper")), "tar": _f(p.get("nozzle_target_temper"))})
    temps.append({"label": "Bed", "cur": _f(p.get("bed_temper")), "tar": _f(p.get("bed_target_temper"))})
    ch, tar = _temp(((dev.get("ctc") or {}).get("info") or {}).get("temp"))       # H2 series: the target is in the same number
    if ch is None:
        ch = _f(p.get("chamber_temper"), None)
    if ch is not None and printer not in NO_CHAMBER_SENSOR:
        temps.append({"label": "Chamber", "cur": ch, "tar": tar})

    def nozzle(n: dict) -> dict:
        # type code of the H2 series, e.g. "HS01": the first two letters are the flow (HS standard, HH high flow),
        # the digits the nozzle material (00 stainless steel, 01 hardened steel). A stock H2C reports HS01 for its
        # 0.4/0.6 mm hotends and HS00 for the 0.2 mm one. Before, "H…" was read as hardened and "…01" as high flow.
        typ = (n.get("type") or "").upper()
        chip = n.get("sn") not in (None, "", "N/A")
        return {"id": int(n.get("id", -1)), "diameter": _f(n.get("diameter")), "type": typ,
                "material": {"00": "stainless steel", "01": "hardened steel"}.get(typ[2:4], ""),
                "flow": {"HH": "High Flow", "HS": "Standard"}.get(typ[:2], ""),
                # a hotend without a chip (the left one of the H2C) has no running time
                "hours": round((_f(n.get("p_t"), 0) or 0) / 3600, 1) if chip or _f(n.get("p_t"), 0) else None,
                "filament_id": n.get("fila_id") or "",
                "color": "#" + (n.get("color_m") or "00000000")[:6] if (n.get("color_m") or "00000000")[6:8] not in ("00", "") else None,
                "sn": n.get("sn") if n.get("sn") not in (None, "N/A") else ""}
    # on the nozzles: id 0 is the right one, 1 the left one (H2 series); left first, as the temperatures
    two = len(ext) > 1 or sum(1 for n in noz if int(n.get("id", -1)) < 16) > 1
    side = lambda i: ("Nozzle R" if i == 0 else "Nozzle L") if two else "Nozzle"
    mounted = [dict(nozzle(n), where=side(int(n["id"])))
               for n in sorted((n for n in noz if int(n.get("id", -1)) < 16), key=lambda n: -int(n["id"]))]
    if not mounted and (_f(p.get("nozzle_diameter")) is not None or p.get("nozzle_type")):
        # one nozzle without the H2 list (A1, P1, X1): its diameter and kind ("stainless_steel", "hardened_steel")
        mat = _noz_material(p.get("nozzle_type"))
        mounted = [{"id": 0, "diameter": _f(p.get("nozzle_diameter")), "type": str(p.get("nozzle_type") or ""),
                    "material": {"stainless": "stainless steel", "hardened": "hardened steel"}.get(mat, ""), "flow": "",
                    "hours": None, "filament_id": "", "color": None, "sn": "", "where": "Nozzle"}]
    rack = []
    if has_rack:
        by = {int(n.get("id")): n for n in noz}
        # the rack slot the hotend on the right nozzle was taken from (src_id), when that slot is empty now
        src = int(_f((dev.get("nozzle") or {}).get("src_id"), -1) or -1)
        src = src if 16 <= src < 22 and src not in by else None
        for pos in range(16, 22):
            n = by.get(pos)
            rack.append(dict(nozzle(n), where=f"Rack {pos - 15}") if n else
                        dict({"id": pos, "where": f"Rack {pos - 15}", "empty": True}, **({"on": side(0)} if pos == src else {})))
        for m in mounted:
            if m["id"] == 0 and src:
                m["from"] = f"Rack {src - 15}"
    hms = p.get("hms") or []
    duct = dev.get("airduct") or {}
    air = AIR_MODES.get(duct.get("modeCur")) if isinstance(duct, dict) and duct.get("modeList") else None
    feed = feeding(p)
    return {
        "feeding": feed,
        "model": model, "state": jb["state"], "two_d": jb["two_d"], "at_module": jb["at_module"], "calibration": jb["calibration"],
        "state_text": ("Loading filament" if feed["load"] else "Unloading filament") if feed else "Calibrating" if jb["calibration"] and jb["state"] in ("prepare", "slicing", "running") else "Job running" if jb["two_d"] and jb["state"] == "running" else STATE_TEXT.get(jb["state"], jb["state"] or "–"),
        "name": jb["name"], "progress": jb["progress"], "remaining_min": jb["remaining_min"],
        "layer": jb["layer"], "layers": jb["layers"], "temps": temps,
        "errors": len(hms), "print_error": jb["print_error"], "wifi": p.get("wifi_signal") or "",
        "light": next((l.get("mode") for l in p.get("lights_report") or [] if l.get("node") == "chamber_light"), None),
        "lights": [l.get("node") for l in p.get("lights_report") or [] if l.get("node")],
        "speed": {1: "Silent", 2: "Standard", 3: "Sport", 4: "Turbo"}.get(int(_f(p.get("spd_lvl"), 0) or 0), ""),
        "mounted": mounted, "rack": rack, "air": air, "switch": track_switch(p),
        # bed control (advanced): homed Z axis (home_flag bit 2; 0 = not reported, counts as homed, as in Bambu Studio);
        # on an A1 the bed does not move up and down, the Z axis is the gantry
        "home_z": _home_z(p), "slinger": printer in BED_SLINGER if printer else None,       # None: not known which way it moves
        "ctl": _ctl_view(p, dev, duct, printer),
    }


def _ctl_view(p: dict, dev: dict, duct: dict, printer: str) -> dict:
    """What the advanced control offers: the heaters with their extruder, the fans (0-100 %), the air duct modes,
    the print speed level. Fans: the H2 series lists them in device.airduct.parts (id >> 4: 1 part cooling,
    2 auxiliary, 3 chamber), older printers report cooling/big_fan1/big_fan2 in steps of 0-15."""
    ext = ((dev.get("extruder") or {}).get("info")) or []
    heat = [{"part": "nozzle", "nozzle": int(e.get("id", 0)), "label": ("Nozzle R" if int(e.get("id", 0)) == 0 else "Nozzle L")
             if len(ext) > 1 else "Nozzle", "cur": _temp(e.get("temp"))[0], "tar": _temp(e.get("temp"))[1]}
            for e in sorted(ext, key=lambda e: -int(e.get("id", 0)))] or \
           [{"part": "nozzle", "nozzle": 0, "label": "Nozzle", "cur": _f(p.get("nozzle_temper")), "tar": _f(p.get("nozzle_target_temper"))}]
    heat.append({"part": "bed", "label": "Bed", "cur": _f(p.get("bed_temper")), "tar": _f(p.get("bed_target_temper"))})
    top = heat_max(printer)
    if dev.get("ctc") and "chamber" in top:       # others name the temperature there as well
        cur, tar = _temp(((dev.get("ctc") or {}).get("info") or {}).get("temp"))
        heat.append({"part": "chamber", "label": "Chamber", "cur": cur, "tar": tar})
    for h in heat:
        h["max"] = top[h["part"]]
    names = {1: "Part cooling fan", 2: "Auxiliary fan", 3: "Chamber fan"}
    if isinstance(duct, dict) and duct.get("parts"):
        fans = [{"id": int(x.get("id", 0)) >> 4, "name": names[int(x.get("id", 0)) >> 4], "pct": int(_f(x.get("state"), 0) or 0)}
                for x in duct["parts"] if int(x.get("id", 0)) >> 4 in names]
        modes = [{"id": m.get("modeId"), "name": AIR_MODES[m.get("modeId")]} for m in duct.get("modeList") or []
                 if m.get("modeId") in AIR_MODES and int(duct.get("modeVisable", 0xFF) or 0) >> int(m.get("modeId")) & 1]
    else:
        keys = {1: "cooling_fan_speed"} if printer in BED_SLINGER else {1: "cooling_fan_speed", 2: "big_fan1_speed", 3: "big_fan2_speed"}
        fans = [{"id": i, "name": names[i], "pct": min(100, round((_f(p.get(k), 0) or 0) / 15 * 10) * 10)} for i, k in keys.items()]
        modes = []
    return {"heat": heat, "fans": fans, "air_modes": modes, "air_mode": duct.get("modeCur") if modes else None,
            "speed": int(_f(p.get("spd_lvl"), 0) or 0), "dry": {m: v[:4] for m, v in DRY_PRESETS.items()},
            "gentle": {m: [dry_gentle(m, ht)[k] for k in ("temp", "hours") for ht in (False, True)] for m in DRY_PRESETS},
            "options": print_options(p, printer), "calib": calib_steps(p, printer), "kvals": one_nozzle(p),
            "skip": can_skip(p), "hotends": hotend_read(p), "ams": ams_settings(p, printer), "nozzle": nozzle_choice(p, printer),
            "rack": rack_place(p)}


# the nozzles Bambu Lab makes for the printers that have to be told which one is in them
NOZZLES = {"stainless_steel": (0.2, 0.4), "hardened_steel": (0.4, 0.6, 0.8)}


def nozzle_choice(p: dict, printer: str) -> Optional[dict]:
    """The nozzle the printer believes it has and those it can be told: {"now": [type, diameter], "all": [[type, diameter]]}.
    None where it is not asked: the H2 series and newer ones read theirs, and the newer protocol (cfg, fun, aux, stat) has
    no command for it any more, there it is set on the printer's screen."""
    if printer not in ("A1", "A1 mini", "P1P", "P1S", "X1 Carbon", "X1", "X1E") or not one_nozzle(p) \
            or all(k in p for k in ("cfg", "fun", "aux", "stat")) or p.get("nozzle_type") not in NOZZLES or not _f(p.get("nozzle_diameter")):
        return None
    return {"now": [p["nozzle_type"], _f(p["nozzle_diameter"])], "all": [[t, d] for t, ds in NOZZLES.items() for d in ds]}


def ams_settings(p: dict, printer: str) -> list:
    """The settings of the AMS (of all units of a printer at once), as Bambu Studio's "AMS settings" reads and offers them:
    [{key, on}]. insert / power_on: reads the chips when a spool is put in / when the printer starts; remain: estimates what
    is left; refill: goes on with the same filament from another slot; air: air print detection (there on the A1 only).
    Newer firmware says it in "cfg", older in print.ams and home_flag. Only what the printer reports."""
    a = p.get("ams") if isinstance(p.get("ams"), dict) else {}
    if not _units(a):
        return []
    lite = not any(_measures(u, printer) for u in _units(a))       # an A1 can also have a real AMS
    st = _ams_state(p)
    show = {"insert": not lite, "power_on": True, "remain": not lite and not _fun_bit(p, 6, "fun2"), "refill": True,
            "air": printer in AMS_LITE and lite and bool(_bits(p.get("home_flag"), 29))}
    return [{"key": k, "on": bool(st[k])} for k in ("insert", "power_on", "remain", "refill", "air") if show[k] and st[k] is not None]


def _ams_state(p: dict) -> dict:
    """What the printer says about each setting of the AMS, None where it says nothing."""
    a, hf = p.get("ams") if isinstance(p.get("ams"), dict) else {}, p.get("home_flag")
    cfg = p.get("cfg") if isinstance(p.get("cfg"), str) and p.get("cfg") else None
    if cfg:
        out = {k: _bits(cfg, b, hexstr=True) for k, b in (("insert", 0), ("power_on", 1), ("remain", 17), ("refill", 18))}
    else:
        remain = a.get("calibrate_remain_flag")
        out = {"insert": a.get("insert_flag"), "power_on": a.get("power_on_flag"),
               "remain": remain if remain is not None else _bits(hf, 7), "refill": _bits(hf, 10)}
    return {**out, "air": _bits(hf, 28)}


def _rack_idle(p: dict) -> bool:
    """The hotend rack does nothing now, and nothing else that would be in its way: no reading, no filament change, no update."""
    dev = p.get("device") or {}
    return not int(_f((dev.get("nozzle") or {}).get("state"), 0) or 0) >> 4 & 15 and int(_f((dev.get("holder") or {}).get("stat"), -1)) == 0 \
        and int(_f(p.get("ams_status"), 0) or 0) >> 8 != 1 and int(_f((p.get("upgrade_state") or {}).get("dis_state"), 0) or 0) != 2


def hotend_read(p: dict) -> Optional[dict]:
    """Reading the hotends of the rack again (H2C), as "Read All" in Bambu Studio: {"ok": possible now, "n", "of": how far
    a reading that runs is (0 of 0: none)}. None without a rack. Whether it prints is checked where the command is sent."""
    dev = p.get("device") or {}
    noz, holder = dev.get("nozzle") or {}, dev.get("holder")
    if not isinstance(holder, dict) or not isinstance(noz, dict):
        return None
    st = int(_f(noz.get("state"), 0) or 0)
    ok = _rack_idle(p) and any(int(_f(x.get("id"), -1)) == 0 or int(_f(x.get("id"), -1)) >= 16 for x in noz.get("info") or [])
    return {"ok": ok, "n": st >> 8 & 15, "of": st >> 4 & 15}


RACK_POS = {"a": 1, "b": 2, "home": 0}      # where the hotend rack can go, and the number of the command for it


def rack_place(p: dict) -> Optional[dict]:
    """The hotend rack of the H2C with its two rows: {"at": "a" / "b" (that row is raised) / "home", "ok": can be moved now}.
    None without one, with one of another kind (holder.info2, bits 1-4), one that is not calibrated, or at an unknown place."""
    h = (p.get("device") or {}).get("holder")
    if not isinstance(h, dict) or "info" not in h:
        return None
    more = h.get("info2")
    kind, cal = (_bits(more, 1, 4), _bits(more, 0)) if more is not None else (0, h.get("info"))
    at = {1: "a", 2: "b", 3: "home"}.get(h.get("pos"))
    return {"at": at, "ok": _rack_idle(p)} if kind == 0 and cal == 1 and at else None


def can_skip(p: dict) -> bool:
    """Can the printer skip objects of a running print? Bit 49 of "fun", as in Bambu Studio. Firmware that reports no "fun"
    (A1) does not say so, but it takes the command (tried on an A1) and lists what it skipped in "s_obj"."""
    return _fun_bit(p, 49) if p.get("fun") else isinstance(p.get("s_obj"), list)


# --- print options and calibration, as Bambu Studio's "Print options" and "Calibration" (DevPrintOptions, Calibration.cpp)
# by model (resources/printers/*.json there): AI monitoring with the camera, first layer inspection (lidar), build plate marker
AI_MONITOR = ("X1 Carbon", "X1", "X1E", "H2D", "H2C", "H2S", "H2D Pro", "P2S", "X2D")
FIRST_LAYER = ("X1 Carbon", "X1", "X1E")
LEVELS = ("low", "medium", "high")
# key -> the camera module that switches it (xcam_control_set) or the field of print_option
XCAM_MODULES = {"ai": "printing_monitor", "spaghetti": "spaghetti_detector", "pileup": "pileup_detector", "clump": "clump_detector",
                "airprint": "airprint_detector", "fod": "fod_check", "displacement": "model_movement_check",
                "first_layer": "first_layer_inspector", "plate": "buildplate_marker_detector", "plate_align": "plate_offset_switch"}
PRINT_OPTIONS = {"sound": "sound_enable", "tangle": "filament_tangle_detect", "blob": "nozzle_blob_detect", "airflow": "air_printing_detection"}
DOOR = {1: "tell", 2: "pause", 3: "slow"}       # what the printer does when its door is opened during a print
KEEPS_FILES = ("X1 Carbon", "X1E", "H2D", "H2C", "H2S", "H2D Pro", "P2S", "X2D")      # those that keep sent print files on their storage
RACK_S = 10                 # so long after a command for the hotend rack no other one goes out
RACK_MOVE_S = 30            # … after a move, unless it has arrived (seen on an H2C: 5 to 24 s)
HOLD_S = 8                  # so long after a change the printer may take to report it (seen on an H2C: 4 s for the air duct)
ANSWER_S = 10               # so long a print error takes no second answer
NOZZLE_WAITS = (1, 2, 3)    # so long after it was told its nozzle the printer may take to report it
K_WAITS = (.5, 1.5, 3)      # so long after a change of a flow dynamics profile its table is read again
# written to the log during a calibration
CALIB_LOG = ("gcode_state", "gcode_file", "subtask_name", "subtask_id", "task_id", "job_id", "print_type", "stg_cur", "mc_percent", "mc_remaining_time", "print_error")
# calibration steps: their bit in the "calibration" command
CALIB_BITS = {"lidar": 0, "bed": 1, "vibration": 2, "motor_noise": 3, "nozzle": 4, "bed_hot": 5, "clump": 6}


def _bits(v, start: int, n: int = 1, hexstr: bool = False) -> Optional[int]:
    try:
        x = int(str(v), 16) if hexstr else int(v)
    except (TypeError, ValueError):
        return None
    return x >> start & ((1 << n) - 1)


def print_options(p: dict, printer: str) -> list:
    """The print options the printer reports, read as Bambu Studio reads them: [{key, group (ai/plate/general), on, level,
    levels}], level: how sensitive, or what it does then. Only what this printer has: newer firmware says so in fun/fun2 and xcam.cfg, older in home_flag."""
    xc = p.get("xcam") if isinstance(p.get("xcam"), dict) else {}
    cfg = p.get("cfg") if isinstance(p.get("cfg"), str) and p.get("cfg") else None
    xcfg, hf = xc.get("cfg"), int(_f(p.get("home_flag"), 0) or 0)
    has_fun = bool(p.get("fun"))
    out = []

    def add(key, group, on, level=None, levels=()):
        if on is not None:
            out.append({"key": key, "group": group, "on": bool(on), **({"level": level, "levels": list(levels)} if levels else {})})
    if xcfg is not None:        # H2 series and newer: each AI detection of its own, with a sensitivity of 0-2
        for key, bit, sup in (("spaghetti", 7, 42), ("pileup", 10, 43), ("clump", 13, 44), ("airprint", 16, 45)):
            if _fun_bit(p, sup):
                add(key, "ai", _bits(xcfg, bit), {0: "low", 1: "medium", 2: "high"}.get(_bits(xcfg, bit + 1, 2), "medium"), LEVELS)
        for key, bit, sup in (("fod", 21, 13), ("displacement", 22, 14)):
            if _fun_bit(p, sup, "fun2"):
                add(key, "ai", _bits(xcfg, bit))
    elif printer in AI_MONITOR:
        if cfg:
            on, lv = _bits(cfg, 15, hexstr=True), {0: "never_halt", 1: "low", 2: "medium", 3: "high"}.get(_bits(cfg, 13, 2, True))
        else:
            on, lv = xc.get("printing_monitor", xc.get("spaghetti_detector")), xc.get("halt_print_sensitivity")
        add("ai", "ai", on, lv if lv in ("never_halt",) + LEVELS else "medium", ("never_halt",) + LEVELS)
    if printer in FIRST_LAYER:
        add("first_layer", "plate", _bits(cfg, 12, hexstr=True) if cfg else xc.get("first_layer_inspector"))
    if p.get("support_build_plate_marker_detect") is not False:
        add("plate", "plate", xc.get("buildplate_marker_detector"))
    if xcfg is not None and _fun_bit(p, 2, "fun2"):
        add("plate_align", "plate", _bits(xcfg, 20))
    rec = (p.get("ipcam") or {}).get("ipcam_record") if isinstance(p.get("ipcam"), dict) else None
    if rec in ("enable", "disable"):      # print recording (X1, H2 series): the camera records every print to the SD card
        add("recording", "general", rec == "enable")
    # all of Bambu Lab's printers can do it; its state is always in the report (only an early firmware of the X1 could not)
    if p.get("support_auto_recovery_step_loss", printer in MODELS.values()) and (cfg or p.get("home_flag") is not None):
        add("auto_recovery", "general", _bits(cfg, 16, hexstr=True) if cfg else hf >> 4 & 1)
    smart = cfg and _fun_bit(p, 15, "fun2")
    for key, fun, sup, val, cbit in (("sound", 8, 18, 17, 22), ("tangle", 9, 19, 20, 23), ("blob", 13, 25, 24, 24)):
        if (_fun_bit(p, fun) if has_fun else hf >> sup & 1) and not (key == "blob" and smart):
            add(key, "general", _bits(cfg, cbit, hexstr=True) if cfg else hf >> val & 1)
    if not cfg:
        return out
    # only the newer firmware has these: whether in fun/fun2, the state in cfg
    if smart:       # 0 off, 1 on, 2 the printer decides by the filament
        n = _bits(cfg, 43, 2, True)
        add("blob_smart", "general", n, "always" if n == 1 else "auto", ("auto", "always"))
    if _fun_bit(p, 32, "fun2"):
        add("airflow", "general", _bits(cfg, 41, hexstr=True))
    if _fun_bit(p, 12):       # 3: it goes on slowly, wants a word of warning; only shown when it was set on the printer
        n = _bits(cfg, 20, 2, True)
        add("door", "general", n, DOOR.get(n, "tell"), ("tell", "pause") + (("slow",) if n == 3 else ()))
    if _fun_bit(p, 62) and _bits(cfg, 32, 2, True) in (0, 1):     # 2: not while the heating maintenance runs
        add("idle_heat", "general", _bits(cfg, 32, 2, True))
    if _fun_bit(p, 4, "fun2") and p.get("gcode_state") not in ("PREPARE", "SLICING", "RUNNING", "PAUSE"):    # not to be changed while it prints
        n, duct = _bits(cfg, 36, 2, True), (p.get("device") or {}).get("airduct") or {}
        two = any(int(_f(x.get("id"), 0) or 0) >> 4 == 3 for x in duct.get("parts") or [])       # with an exhaust fan it can blow it out
        add("purify", "general", n, "out" if n == 2 else "inside", ("inside", "out") if two else ())
    if printer in KEEPS_FILES:
        add("keep_files", "general", _bits(cfg, 19, hexstr=True))
    return out


def calib_steps(p: dict, printer: str) -> list:
    """The calibration steps Bambu Studio offers for this printer (its order): the lidar on the X1, bed leveling and
    vibration on all, motor noise on the A1 (or when the printer says so), nozzle offset and the bed hot on the H2 series."""
    steps = (["lidar"] if printer.startswith("X1") else []) + ["bed", "vibration"]
    noise = _fun_bit(p, 10) if p.get("fun") else bool(int(_f(p.get("home_flag"), 0) or 0) >> 21 & 1)
    if printer in ("A1", "A1 mini") or noise:
        steps.append("motor_noise")
    if printer in ("H2D", "H2C", "H2D Pro", "X2D"):
        steps += ["nozzle", "bed_hot"]
    if printer in ("H2S", "P2S"):
        steps += ["bed_hot", "clump"]
    return steps


# how hot each model goes and whether it heats its chamber, from Bambu Studio's resources/printers/*.json (the ranges of the
# temperatures there): nozzle, bed, chamber (None: it only measures it, or not even that)
HEAT = {"X1 Carbon": (300, 120, None), "X1": (300, 120, None), "X1E": (320, 110, 60), "P1P": (300, 100, None), "P1S": (300, 100, None),
        "P2S": (300, 110, None), "P3C": (300, 110, None), "A1 mini": (300, 80, None), "A1": (300, 100, None), "A2L": (300, 80, None),
        "X2D": (300, 120, 65), "H2D": (350, 120, 65), "H2D Pro": (350, 120, 65), "H2C": (350, 120, 65), "H2S": (350, 120, 65), "H3C": (350, 120, 65)}


def heat_max(printer: str) -> dict:
    """How hot the heaters of this model may be set. A model not listed: what every one of them stands."""
    return {k: v for k, v in zip(("nozzle", "bed", "chamber"), HEAT.get(printer, (300, 80, None))) if v}


# printers without an enclosure, and the ones whose AMS is an AMS lite
NO_ENCLOSURE = ("A1", "A1 mini", "A2L", "P1P")
AMS_LITE = ("A1", "A1 mini", "A2L")
# not CoreXY ("i3" there): the bed moves along Y, the gantry along Z (Bambu Studio turns Y and Z round for them)
BED_SLINGER = ("A1", "A1 mini", "A2L")


def _home_z(p: dict) -> bool:
    hf = int(_f(p.get("home_flag"), 0) or 0)
    return hf == 0 or bool(hf >> 2 & 1)


def signed(p: dict) -> bool:
    """The printer takes only commands signed by Bambu (authorization control; developer mode off), read from its own
    status without sending anything: bit 29 of "fun", or bit 4 of "flag3" on firmware that reports no "fun" (A1)."""
    if p.get("fun"):
        return _fun_bit(p, 29)
    f3 = p.get("flag3")
    return isinstance(f3, int) and bool(f3 >> 4 & 1)


def _fun_bit(p: dict, bit: int, key: str = "fun") -> bool:
    """A capability bit of the printer's "fun" / "fun2" (hex) field, as Bambu Studio reads it."""
    try:
        return bool(int(str(p.get(key)), 16) >> bit & 1) if p.get(key) else False
    except ValueError:
        return False


def _can_dry(p: dict, unit: dict) -> bool:
    """The AMS can dry from afar: the printer says so ("fun2" bit 5), the unit has a heater (AMS 2 Pro, AMS HT:
    they report dry_setting)."""
    return _fun_bit(p, 5, "fun2") and isinstance(unit.get("dry_setting"), dict)


# drying in the AMS per material, after Bambu Lab's filament profiles: °C in an AMS 2 Pro and in an AMS HT, hours in
# each, and the softening point (sent along as the cooling temperature, as Bambu Studio does)
DRY_PRESETS = {
    "PLA": (45, 45, 12, 12, 50), "PETG": (65, 65, 12, 12, 60), "PET": (65, 65, 12, 12, 60),
    "ABS": (65, 80, 12, 8, 80), "ASA": (65, 80, 12, 8, 85), "HIPS": (65, 80, 12, 12, 80),
    "TPU": (65, 75, 12, 18, 50), "PA": (65, 85, 12, 12, 150), "PC": (65, 80, 12, 8, 90), "PVA": (65, 85, 12, 18, 75),
}
DRY_MAX = {False: 65, True: 85}       # AMS 2 Pro, AMS HT
DRY_LOW = 45                          # the lowest either takes in Bambu Studio (DevDryer.cpp)


def dry_preset(material: str, ht: bool) -> dict:
    m = (material or "").upper().split("-")[0].split(" ")[0]
    m = "PA" if m.startswith("PA") else m
    t2, tht, h2, hht, soft = DRY_PRESETS.get(m, (45, 45, 8, 8, 50))
    return {"temp": tht if ht else t2, "hours": hht if ht else h2, "soft": soft, "max": DRY_MAX[ht]}


def dry_gentle(material: str, ht: bool) -> dict:
    """Less hot than the preset, but longer: an AMS HT as an AMS 2 Pro dries it, else 5 °C less and half as long again.
    It still counts as dried. Already at the lowest temperature: as the preset."""
    p, two = dry_preset(material, ht), dry_preset(material, False)
    temp = max(DRY_LOW, min(two["temp"], p["temp"] - 5))
    hours = p["hours"] if temp == p["temp"] else min(24, max(two["hours"], -(-p["hours"] * 3 // 2)))
    return {**p, "temp": temp, "hours": hours}


def dried(material: str, ht: bool, temp: Optional[float], minutes: float) -> bool:
    """This long at this temperature dried the material: up to 5 °C below its preset, and at least two thirds of its time
    (an AMS HT may as well do it as an AMS 2 Pro does: less hot, longer)."""
    return any(temp is not None and temp >= p["temp"] - 5 and minutes >= p["hours"] * 40 for p in (dry_preset(material, h) for h in {False, ht}))


def dry_plan(p: dict, uid: int, materials: list) -> Optional[dict]:
    """How this AMS dries everything that lies in it (materials) without softening any of it: the lowest temperature of
    their presets, the longest time. None: it cannot dry from afar."""
    unit = next((u for u in _units(p.get("ams") or {}) if int(_f(u.get("id"), -1)) == uid), None)
    if not unit or not _can_dry(p, unit):
        return None
    ht = uid >= HT_BASE
    ps = [(dry_preset(m, ht), m) for m in materials or [""]]
    low = min(ps, key=lambda x: (x[0]["temp"], x[0]["soft"]))
    m = low[1].upper().split("-")[0].split(" ")[0]
    m = "PA" if m.startswith("PA") else m
    return {"ams": uid, "name": unit_name(uid), "temp": low[0]["temp"], "hours": max(x[0]["hours"] for x in ps),
            "filament": m if m in DRY_PRESETS else "PLA"}


# a spool for an AMS slot that has no Bambu Lab tag: the filament as the printer knows it. Bambu Lab's generic
# profiles (their filament ids) and nozzle ranges
GENERIC = {"PLA": ("GFL99", 190, 240), "PETG": ("GFG99", 220, 260), "PET": ("GFG99", 220, 260),
           "ABS": ("GFB99", 240, 280), "ASA": ("GFB98", 240, 280), "HIPS": ("GFS98", 220, 270),
           "TPU": ("GFU99", 200, 250), "PA": ("GFN99", 260, 300), "PC": ("GFC99", 260, 290), "PVA": ("GFS99", 190, 240)}


def generic_name(fid: str) -> str:
    """Bambu's id of a generic profile as Bambu names it (GFL99 -> "Generic PLA"), else ""."""
    return next((f"Generic {m}" for m, g in GENERIC.items() if g[0] == fid and m != "PET"), "")


def filament_setting(material: str, hex_: str, material_id: str = "") -> dict:
    """What "ams_filament_setting" needs for a spool: type, filament id, color (RRGGBBAA), nozzle range."""
    m = (material or "PLA").upper()
    m = "PA" if m.startswith("PA") else m
    fid, lo, hi = GENERIC.get(m, GENERIC["PLA"])
    return {"tray_type": m if m in GENERIC else "PLA", "tray_info_idx": material_id or fid,
            "tray_color": ((hex_ or "#FFFFFF").lstrip("#")[:6].upper() or "FFFFFF") + "FF",
            "nozzle_temp_min": lo, "nozzle_temp_max": hi}


# the same for a holder nothing hangs on, as "Reset" in Bambu Studio sends it
NO_FILAMENT = {"tray_type": "", "tray_info_idx": "", "tray_color": "FFFFFF00", "nozzle_temp_min": 0, "nozzle_temp_max": 0}


# no temperature sensor in the chamber: they send a fixed 5 °C
NO_CHAMBER_SENSOR = ("A1", "A1 mini", "A2L", "P1P", "P1S")


def _noz_material(t: str) -> str:
    """"stainless" or "hardened" from nozzle_type ("stainless_steel", "hardened_steel") or an H2 type code (HS00/HS01)."""
    t = (t or "").lower()
    if "stainless" in t or (len(t) >= 4 and t[:1] == "h" and t[2:4] == "00"):
        return "stainless"
    if "hardened" in t or (len(t) >= 4 and t[:1] == "h" and t[2:4] == "01"):
        return "hardened"
    return ""


def slot_nozzles(state: dict) -> dict:
    """Which nozzle(s) may feed each slot, for the filament check at print start: {slot name: [{"diameter", "material"}]}
    plus "*" for all nozzles of the printer. H2 series: an AMS is tied to one nozzle (bits 8-11 of its "info":
    0 right, 1 left, 14 = through a Filament Track Switch, then the switch tells where a loaded slot goes). Slots whose
    nozzle is unknown (external holders, a slot not in the switch) get all nozzles."""
    p = state.get("print") or {}
    dev = p.get("device") or {}
    noz = [n for n in ((dev.get("nozzle") or {}).get("info") or []) if int(_f(n.get("id"), -1)) < 16]
    by_ext = {int(_f(n.get("id"), 0)): {"diameter": _f(n.get("diameter")), "material": _noz_material(n.get("type"))} for n in noz}
    if not by_ext:   # one nozzle
        d = _f(p.get("nozzle_diameter"))
        if d is None and not p.get("nozzle_type"):
            return {}
        one = [{"diameter": d, "material": _noz_material(p.get("nozzle_type"))}]
        return {"*": one}
    out = {"*": list(by_ext.values())}
    fs = dev.get("fila_switch") if isinstance(dev.get("fila_switch"), dict) else {}
    lanes = {}
    for i, v in enumerate((fs.get("in") or [])[:2]):
        us = _split_slot(int(v)) if isinstance(v, (int, float)) and v >= 0 else None
        o = (fs.get("out") or [None, None])[i] if i < len(fs.get("out") or []) else None
        if us and o in by_ext:
            lanes[us] = by_ext[o]
    for u in _units(p.get("ams") or {}):
        uid = int(_f(u.get("id"), 0))
        try:
            ext = (int(str(u.get("info") or "0"), 16) >> 8) & 0xF
        except ValueError:
            ext = None
        for tr in u.get("tray") or []:
            tid = int(_f(tr.get("id"), 0))
            n = by_ext.get(ext) if ext in (0, 1) else lanes.get((uid, tid))
            if n:
                out[_slot_name(uid, tid)] = [n]
    return out


def slot_sides(state: dict) -> dict:
    """{AMS unit or external holder: 1 left, 2 right} on a printer with two nozzles, as startcmd.plate names the sides; what
    feeds both (Filament Track Switch) or does not say is left out. Holders: 255 is the right one (seen on an H2C), 254 the left one."""
    p = state.get("print") or {}
    noz = ((p.get("device") or {}).get("nozzle") or {}).get("info") or []
    if not {0, 1} <= {int(_f(n.get("id"), -1)) for n in noz if isinstance(n, dict)}:
        return {}
    out = {}
    for u in _units(p.get("ams") or {}):
        try:
            ext = (int(str(u.get("info") or "0"), 16) >> 8) & 0xF if u.get("info") else None
        except ValueError:
            ext = None
        if ext in (0, 1):
            out[int(_f(u.get("id"), 0))] = 2 - ext
    if len(_ext_trays(p)) > 1 and not track_switch(p):
        out.update({254: 1, 255: 2})
    return out


def apart(sides: dict, a: int, b: int) -> bool:
    """These two slots (global numbers) feed different nozzles: one cannot take over from the other. sides: slot_sides()"""
    x, y = (sides.get(g if g >= HT_BASE else g // 4) for g in (a, b))
    return bool(x and y) and x != y


def nozzle_sizes(state: dict) -> list:
    """Every nozzle diameter the printer can print with: the mounted ones and, on the H2C, the hotends in its rack (it
    changes them by itself during a print). For the print queue: a file sliced for a 0.2 mm nozzle fits when one lies
    in the rack."""
    p = state.get("print") or {}
    info = (((p.get("device") or {}).get("nozzle") or {}).get("info")) or []
    out = {_f(n.get("diameter")) for n in info if isinstance(n, dict)}
    out |= {n.get("diameter") for n in slot_nozzles(state).get("*") or []}
    return sorted(d for d in out if d)


def track_switch(p: dict):
    """#112: Filament Track Switch (H2 series), None without one. device.fila_switch: "in" = the slot in each of its
    two inputs ((unit << 8) + slot, -1 = empty), "out" = the extruder each input leads to (0 right, 1 left, 14 = none).
    Seen on an H2C: idle {in:[-1,-1], out:[14,14], stat:1}, printing from AMS 2 slot 3 {in:[258,-1], out:[0,1], stat:0}."""
    fs = (p.get("device") or {}).get("fila_switch")
    if not isinstance(fs, dict):
        return None
    ins, outs = fs.get("in") or [], fs.get("out") or []
    lanes = []
    for i, v in enumerate(ins[:2]):
        us = _split_slot(int(v)) if isinstance(v, (int, float)) and v >= 0 else None
        o = outs[i] if i < len(outs) else None
        lanes.append({"slot": (_ext_name(us[0]) if us[0] in (254, 255) else _slot_name(*us)) if us else "",
                      "nozzle": {0: "right", 1: "left"}.get(o, "")})
    return {"lanes": lanes}


def summarize(state: dict) -> dict:
    from . import firmware
    p = state.get("print") or {}
    ts = trays(state)
    return {
        "printer": state.get("_model") or "",
        "job": job(state),
        "trays": len([t for t in ts if t["ams"]]),
        "ams_units": len((p.get("ams") or {}).get("ams") or []),
        "nozzle": f"{p.get('nozzle_diameter', '')} {p.get('nozzle_type', '')}".strip(),
        "firmware": firmware.installed(state),
    }


# ---------------------------------------------------------------- persistent connection

WEIGHT_WAITS = (20, 40, 60, 120, 180, 300)    # seconds between attempts to read a print file (#188)
MAP_FRESH = 300     # seconds: an ams_mapping older than this at the start of a print belongs to an earlier one
SENT_FOR = 900      # seconds: a print of the name sent last that begins later came from elsewhere
MOVE_WAIT = 1.0   # seconds to wait for a refusal of a move or of homing (they are not answered otherwise)


class BambuThread(threading.Thread):
    """Keeps the connection, merges the state and reports changes (on_change)."""

    def __init__(self, pid: str, on_change: Callable[[str, dict], None]):
        super().__init__(daemon=True, name=f"bambu-{pid}")
        self.pid = pid
        self._notify = on_change
        self._stop = False
        self.state = {"status": "off", "detail": "not set up (optional)"}
        self.raw: dict = {}
        self._reload = threading.Event()
        self._lock = threading.Lock()
        self._ams_lock = threading.Lock()       # one change of the AMS settings after the other: see "ams_option"
        self._sig = None
        self._fetching = False
        self._wtry = (None, 0, 0.0)  # print file: (task, failed attempts, next attempt not before)
        self._was_active = False     # the last report showed a print running
        self._jnow = ("", "")        # its task and name
        self._far, self._heard = 0.0, 0.0        # how far it was at the last report, and when that came
        self.print_no = 0            # counts the prints seen: the same file again has the same task id
        self._used: set = set()      # slots seen feeding the nozzle in the running (or last) print
        self.total_min: Optional[float] = None      # duration of the whole print, as the printer announced it
        self._jstate = ""            # job state of the last report
        self._sure = True            # the print file was read while it certainly was the one being printed
        self._again = False          # read it once more
        self._read_map: list = []    # the slots it was read with
        self._hum: tuple = ([], 0.0)     # the humidity of each slot's AMS as last told, and when
        self._map_at = 0.0           # when the printer last sent ams_mapping
        self._plate = 0              # the plate it prints, when that is certain
        self._sent: Optional[tuple] = None       # the last print started here: (job name, plate, when, print_no then, path on the printer)
        self._cali: Optional[dict] = None        # what it reported last while calibrating (CALIB_LOG)
        self._cali_left: Optional[dict] = None   # see _calib_left()
        self.archived: Optional[dict] = None     # the running print's file in the print archive (task, name, sha, plate)
        self._mqtt = None        # active client while connected
        self._serial = ""
        self._bits = None        # AMS presence/reading bits of the last report
        self._soon: list = []    # times at which to ask for the full state again (after a spool change)
        self._replies: dict = {}  # COD-5: the printer's answers to commands of ours: sequence_id -> (result, reason, data)
        self._ktab = None         # flow dynamics profiles: ((cali_version, nozzle diameter), rows), k_table()
        self._answered = (0, 0.0)  # the print error answered last and when, answer()
        self._rack_until, self._rack_to = 0.0, None     # no other command for the hotend rack before, unless it is there: _rack_once()
        self._held: dict = {}     # what was changed here and is not reported yet: key -> (value, until when), _hold()
        self._gone: dict = {}     # AMS unit -> since when the reports miss it, drop_gone()
        self._logged: dict = {}   # error -> when it was written to the log last, _failed()
        # the job state came in since this connection began: until then the state kept from before the (re)connect
        # may be old (a print may have started meanwhile), so nothing is started on it
        self.fresh = False

    def command(self, payload: dict) -> None:
        """Send a command to the printer (only while connected)."""
        c = self._mqtt
        if c is None or self.state.get("status") != "connected":
            raise ValueError("Printer is not connected")
        info = c.publish(f"device/{self._serial}/request", json.dumps(payload))
        try:
            info.wait_for_publish(5)
            sent = info.is_published()
        except RuntimeError:        # the connection is gone
            sent = False
        if not sent:        # it hangs: the connection is ended here and now, or the command goes out later on its own (when paho closes it)
            try:
                c.socket().shutdown(socket.SHUT_RDWR)
            except (OSError, AttributeError):
                pass
            self._reload.set()
            if not info.is_published():     # it went at the last moment: request() sees the connection end
                raise ValueError("Printer is not connected")

    def reread_slot(self, gid: int) -> dict:
        """Read the tag of an AMS slot again, as "re-read" in Bambu Studio. Printers with the newer protocol (their report
        has cfg/fun/aux/stat, or bit 9 of flag3; H2 series, newer A1/P1/X1 firmware) take "ams_get_rfid" with unit and
        slot, older ones the G-code M620 R<global slot>. Waits a few seconds for the answer: {"ok", "reason"}; without
        an answer ok (the printer does not always answer). A printer with Bambu's authorization control (not in LAN-only mode
        with developer mode) answers "failed" / "mqtt message verify failed": noted in state["locked"], the button then hides."""
        uid, tid = (gid, 0) if gid >= HT_BASE else (gid // 4, gid % 4)
        with self._lock:
            np = self._np(self.raw.get("print") or {})
        return self.request({"print": {"command": "ams_get_rfid", "ams_id": uid, "slot_id": tid}} if np else
                            {"print": {"command": "gcode_line", "param": f"M620 R{gid}\n"}})

    def _np(self, p: dict) -> bool:
        """Newer protocol: the report has cfg/fun/aux/stat, or bit 9 of flag3 (H2 series, newer A1/P1/X1 firmware)."""
        return all(k in p for k in ("cfg", "fun", "aux", "stat")) or bool(int(_f(p.get("flag3"), 0) or 0) >> 9 & 1)

    def control(self, action: str, a: dict) -> dict:
        """Advanced control, with the commands Bambu Studio's device tab sends (JSON on newer firmware, G-code
        before). action: pause/resume/stop, speed {level 1-4}, temp {part nozzle/bed/chamber, nozzle, value},
        fan {fan 1-3, value 0-100}, airduct {mode}, extrude {nozzle, value -10/10}, load/unload {gid},
        dry {ams, filament, temp, hours, soft}, dry_stop {ams}, slot_info {gid, + filament_setting()}, hotends,
        ams_option {key, on}, nozzle {type, diameter}, answer {error, answer}, rack {to}."""
        with self._lock:
            p = dict(self.raw.get("print") or {})
        dev = p.get("device") or {}
        np = self._np(p)
        cmd = lambda **kw: self.request({"print": kw})
        gcode = lambda g: self.request({"print": {"command": "gcode_line", "param": g}})
        def num(k):     # DRU-7: a number, else "Invalid request" (not Python's own error text)
            try:
                v = float(a.get(k))
                if v != v or v in (float("inf"), float("-inf")):
                    raise ValueError
                return int(v)
            except (TypeError, ValueError, OverflowError):
                raise ValueError("Invalid request")
        ext_ids = {int(_f(x.get("id"), -1)) for x in ((dev.get("extruder") or {}).get("info")) or []}
        if action in ("pause", "resume", "stop"):
            return cmd(command=action, param="")
        if action == "speed":
            if num("level") not in (1, 2, 3, 4):
                raise ValueError("Invalid request")
            return self._hold(cmd(command="print_speed", param=str(num("level"))), "speed", num("level"))
        if action == "temp":
            v, part = num("value"), a.get("part")
            top = heat_max(model_name(self._serial or ""))
            if part == "chamber" and not (dev.get("ctc") and part in top):        # COD-4: only a chamber the printer heats
                raise ValueError("Invalid request")
            if not 0 <= v <= top.get(part, -1):
                raise ValueError("Temperature out of range")
            if part == "bed":
                return cmd(command="set_bed_temp", temp=v) if _fun_bit(p, 39) else gcode(f"M140 S{v}\n")
            if part == "chamber":
                return cmd(command="set_ctt", ctt_val=v)
            if len(((dev.get("extruder") or {}).get("info")) or []) > 1:
                if num("nozzle") not in ext_ids:        # COD-4: only extruders the printer reports
                    raise ValueError("Invalid request")
                return cmd(command="set_nozzle_temp", extruder_index=num("nozzle"), target_temp=v)
            return gcode(f"M104 S{v}\n")
        if action == "fan":
            f, v = num("fan"), num("value")
            if f not in (1, 2, 3) or not 0 <= v <= 100:
                raise ValueError("Invalid request")
            v = v // 10 * 10
            if np and (dev.get("airduct") or {}).get("parts"):
                return self.request({"print": {"command": "set_fan", "fan_index": f, "speed": v}}, 4,
                                    lambda q: any(int(x.get("id", 0)) >> 4 == f and int(_f(x.get("state"), -1)) == v for x in ((q.get("device") or {}).get("airduct") or {}).get("parts") or []))
            return gcode(f"M106 P{f} S{int(v * 2.55)} \n")
        if action == "airduct":
            duct = dev.get("airduct")
            modes = (duct.get("modeList") or []) if isinstance(duct, dict) else []
            if num("mode") not in {m.get("modeId") for m in modes if isinstance(m, dict)}:
                raise ValueError("Invalid request")     # COD-4: only the modes the printer offers
            return self._hold(cmd(command="set_airduct", modeId=num("mode"), submode=-1), "air_mode", num("mode"))
        if action == "extrude":
            v, n = num("value"), (num("nozzle") if a.get("nozzle") is not None else 0)
            ext = ((dev.get("extruder") or {}).get("info")) or []
            if ext and n not in ext_ids or not ext and n != 0:
                raise ValueError("Invalid request")
            e = next((x for x in ext if int(x.get("id", 0)) == n), None)
            cur = _temp(e.get("temp"))[0] if e else _f(p.get("nozzle_temper"), 0)
            if v not in (-10, 10):
                raise ValueError("Invalid request")
            if (cur or 0) < 170:
                raise ValueError("Heat the nozzle to at least 170° first")
            return cmd(command="set_extrusion_length", extruder_index=n, length=v) if np else self.move_axis("E", v)
        if action in ("load", "unload", "slot_info"):
            gid = num("gid")
            # DRU-7: AMS slots 0-15, AMS HT 128-135, the external holders 254/255
            if not (0 <= gid < 16 or HT_BASE <= gid <= HT_BASE + 7 or gid in (254, 255)):
                raise ValueError("Only AMS slots")
            uid, tid = (gid, 0) if gid >= HT_BASE or gid >= 254 else (gid // 4, gid % 4)
            tray = next((t for u in _units(p.get("ams") or {}) if int(_f(u.get("id"), -1)) == uid
                         for t in u.get("tray") or [] if int(_f(t.get("id"), -1)) == tid), {})
            mid = lambda t: (int(_f(t.get("nozzle_temp_min"), 0) or 0) + int(_f(t.get("nozzle_temp_max"), 0) or 0)) // 2 or -1
            if action == "slot_info":
                keys = ("tray_type", "tray_info_idx", "tray_color", "nozzle_temp_min", "nozzle_temp_max")
                return cmd(command="ams_filament_setting", ams_id=uid, slot_id=tid, tray_id=254 if gid >= 254 else tid,
                           setting_id="", **{k: a[k] for k in keys})
            ext = a.get("extruder")
            if ext is not None and (num("extruder") not in ext_ids):   # COD-4: an extruder the printer reports
                raise ValueError("Invalid request")
            if gid >= 254:      # an external holder, as Bambu Studio: a single one (vt_tray) is 255 in the newer protocol, 254 before
                tray = tray_at(p, gid)
                if not tray:
                    raise ValueError("Invalid request")
                if action == "unload" and _ext_name(gid) not in ext_loaded(p):
                    raise ValueError("No filament of the external spool is loaded")
                holder, t = gid if p.get("vir_slot") else 255 if np or action == "unload" else 254, mid(tray)
                if action == "unload":
                    return cmd(command="ams_change_filament", ams_id=holder, target=255, slot_id=255,
                               curr_temp=t if t > 0 else 210, tar_temp=t if t > 0 else 210)
                return cmd(command="ams_change_filament", ams_id=holder, target=holder, slot_id=0, curr_temp=t, tar_temp=t,
                           **({"extruder_id": int(ext)} if ext is not None else {}))
            if not tray:        # COD-4: a slot the printer reports, not one of an AMS that was unplugged
                raise ValueError("Only AMS slots")
            if action == "load":
                # with a Filament Track Switch the printer needs the nozzle to feed (extruder 0 right, 1 left), as
                # Bambu Studio asks for it; the temperature of what sits in the nozzle now (-1 unknown), as there
                now = next((x for x in ((dev.get("extruder") or {}).get("info") or []) if ext is not None and int(x.get("id", -1)) == int(ext)), None)
                s = int(_f((now or {}).get("snow"), 0xFFFF) or 0)
                cur = next((t for u in _units(p.get("ams") or {}) if int(_f(u.get("id"), -1)) == s >> 8
                            for t in u.get("tray") or [] if int(_f(t.get("id"), -1)) == s & 0xFF), {}) if s != 0xFFFF else {}
                return cmd(command="ams_change_filament", ams_id=uid, target=gid, slot_id=tid, curr_temp=mid(cur), tar_temp=mid(tray),
                           **({"extruder_id": int(ext)} if ext is not None else {}))
            return cmd(command="ams_change_filament", ams_id=uid, target=255, slot_id=255, curr_temp=mid(tray), tar_temp=mid(tray))
        if action == "option":      # a print option: only one the printer reports (COD-4), its sensitivity from its list
            opt = next((o for o in print_options(p, model_name(self._serial or "")) if o["key"] == a.get("key")), None)
            if not opt or not isinstance(a.get("on"), bool) or "levels" in opt and a.get("level", opt["level"]) not in opt["levels"]:
                raise ValueError("Invalid request")
            return self._hold(self._option(opt, a["on"], a.get("level", opt.get("level"))), "options:" + opt["key"],
                              {"on": a["on"], **({"level": a.get("level", opt["level"])} if "levels" in opt and a["on"] else {})})
        if action == "ams_option":  # a setting of the AMS: only one it reports; the first three go together, the others as they are
            key, on = a.get("key"), a.get("on")
            if not isinstance(on, bool) or key not in {o["key"] for o in ams_settings(p, model_name(self._serial or ""))}:
                raise ValueError("Invalid request")
            with self._ams_lock:        # two switched at once: the second has to know what became of the first
                if key in ("refill", "air"):
                    r = cmd(command="print_option", **{{"refill": "auto_switch_filament", "air": "air_print_detect"}[key]: on})
                else:
                    # one changed a moment ago is perhaps not in its report yet: it must not go back with this
                    now = {**_ams_state(self.snapshot().get("print") or {}), **{k[4:]: v["on"] for k, v in self._holds().items() if k.startswith("ams:")}, key: on}
                    if now["insert"] is None or now["power_on"] is None:
                        raise ValueError("The printer has not reported its state yet")
                    r = cmd(command="ams_user_setting", ams_id=-1, startup_read_option=bool(now["power_on"]),
                            tray_read_option=bool(now["insert"]), calibrate_remain_flag=bool(now["remain"]))
                self._soon = [time.time() + 1.5]        # its next full report says what applies now
                return self._hold(r, "ams:" + key, {"on": on})
        if action == "answer":
            return self.answer(a.get("error"), a.get("answer"))
        if action == "nozzle":      # which nozzle is in: only what its report says afterwards counts
            have, want = nozzle_choice(p, model_name(self._serial or "")), [a.get("type"), a.get("diameter")]
            if not have or want not in have["all"]:
                raise ValueError("Invalid request")
            r = self.request({"system": {"command": "set_accessories", "accessory_type": "nozzle", "nozzle_type": want[0], "nozzle_diameter": want[1]}})
            for wait in NOZZLE_WAITS if r["ok"] else ():
                self.command(copy.deepcopy(PUSHALL))
                time.sleep(wait)
                if (nozzle_choice(self.snapshot().get("print") or {}, model_name(self._serial or "")) or {}).get("now") == want:
                    return r
            if r["ok"]:
                raise ValueError("The printer did not apply the change. Set the nozzle on its screen.")
            return r
        if action == "calibrate":
            steps, can = a.get("steps"), calib_steps(p, model_name(self._serial or ""))
            if not isinstance(steps, list) or not steps or any(s not in can for s in steps):
                raise ValueError("Invalid request")
            return cmd(command="calibration", option=sum(1 << CALIB_BITS[s] for s in set(steps)))
        if action == "hotends":     # read all hotends of the rack again
            if not (hotend_read(p) or {}).get("ok"):
                raise ValueError("The hotend rack is busy or empty. Try again in a moment.")
            self._rack_once()
            return self._rack_send(command="holder_nozzle_refresh", id=0xFF, mode=1)
        if action == "rack":        # raise a row of the hotend rack, or back to the middle
            now, to = rack_place(p), a.get("to")
            if not now or not isinstance(to, str) or to not in RACK_POS or to == now["at"]:
                raise ValueError("Invalid request")
            if not now["ok"]:
                raise ValueError("The hotend rack is busy. Try again in a moment.")
            self._rack_once(now["at"], to)
            return self._rack_send(command="nozzle_holder_ctrl", action=RACK_POS[to])
        if action == "ksel":        # flow dynamics profile of a slot: one of the printer's for its filament, or -1 (default)
            gid, idx = num("gid"), num("cali_idx")
            if not (0 <= gid < 16 or HT_BASE <= gid <= HT_BASE + 7 or gid in (254, 255)):
                raise ValueError("Invalid request")
            tray = tray_at(p, gid)
            fid = tray.get("tray_info_idx") or ""
            if not one_nozzle(p):
                raise ValueError("Invalid request")
            if not fid or idx != -1 and not any(r["cali_idx"] == idx and r["filament_id"] == fid for r in self.k_table()):
                raise ValueError("Invalid request")
            uid, tid = (255, 0) if gid >= 254 else (gid, 0) if gid >= HT_BASE else (gid // 4, gid % 4)
            return cmd(command="extrusion_cali_sel", tray_id=255 if gid >= 254 else gid, ams_id=uid, slot_id=tid, cali_idx=idx,
                       filament_id=fid, nozzle_diameter=nozzle_dia(p))
        if action in ("dry", "dry_stop"):
            uid = num("ams")
            unit = next((u for u in _units(p.get("ams") or {}) if int(_f(u.get("id"), -1)) == uid), None)
            if not unit or not _can_dry(p, unit):
                raise ValueError("This AMS cannot dry")
            if action == "dry_stop":
                return cmd(command="ams_filament_drying", ams_id=uid, mode=0, filament="", temp=0, duration=0, humidity=0,
                           rotate_tray=False, cooling_temp=0, close_power_conflict=False)
            t, h = num("temp"), num("hours")
            if not DRY_LOW <= t <= DRY_MAX[uid >= HT_BASE]:
                raise ValueError("Temperature out of range")
            if not 1 <= h <= 24:        # DRU-6: its own message
                raise ValueError("Please enter 1 to 24 hours")
            fil = str(a.get("filament") or "PLA")
            if fil not in DRY_PRESETS:  # COD-4: only the materials of the presets; the softening point from there, too
                raise ValueError("Invalid request")
            return cmd(command="ams_filament_drying", ams_id=uid, mode=1, filament=fil, temp=t,
                       duration=h, humidity=0, rotate_tray=False, cooling_temp=dry_preset(fil, uid >= HT_BASE)["soft"],
                       close_power_conflict=False)
        raise ValueError("Invalid request")

    def _option(self, opt: dict, on: bool, lv) -> dict:
        """Switch a print option (opt: its entry of print_options()); lv: its level."""
        cmd = lambda **kw: self.request({"print": kw})
        if opt["key"] in XCAM_MODULES:
            how = {"halt_print_sensitivity": lv} if "levels" in opt else {}
            want = (opt["key"], on, lv if on else None)
            return self.request({"xcam": {"command": "xcam_control_set", "module_name": XCAM_MODULES[opt["key"]], "control": on,
                                          "enable": on, "print_halt": True, **how}}, 4,
                                lambda q: any((o["key"], o["on"], o.get("level") if on else None) == want for o in print_options(q, model_name(self._serial or ""))))
        if opt["key"] == "recording":
            return self.request({"camera": {"command": "ipcam_record_set", "control": "enable" if on else "disable"}})
        if opt["key"] == "auto_recovery":
            return cmd(command="print_option", option=int(on), auto_recovery=on)
        if opt["key"] == "door":
            return self.request({"system": {"command": "set_door_stat", "config": {v: k for k, v in DOOR.items()}[lv] if on else 0}})
        if opt["key"] == "keep_files":
            return self.request({"system": {"command": "print_cache_set", "config": on}})
        if opt["key"] == "idle_heat":
            return cmd(command="set_against_continued_heating_mode", enable=on)
        if opt["key"] == "purify":
            return cmd(command="print_option", air_purification=(2 if lv == "out" else 1) if on else 0)
        if opt["key"] == "blob_smart":
            return cmd(command="print_option", nozzle_blob_detect_v2=(1 if lv == "always" else 2) if on else 0)
        return cmd(command="print_option", **{PRINT_OPTIONS[opt["key"]]: on})

    def _rack_once(self, at: Optional[str] = None, to: Optional[str] = None) -> None:
        """One command for the hotend rack at a time: its report needs a moment to say that it moves. at: where it stands
        now, idle; where the last command (to) sent it: that one is done."""
        with self._lock:
            if time.monotonic() < self._rack_until and not (at and at == self._rack_to):
                raise ValueError("The hotend rack is busy. Try again in a moment.")
            self._rack_until, self._rack_to = time.monotonic() + (RACK_MOVE_S if to else RACK_S), to
            self._soon = [time.time() + 1.5, time.time() + RACK_S]

    def _rack_send(self, **kw) -> dict:
        """The command for the rack; one that was refused or did not go out blocks no other."""
        r = {"ok": False}
        try:
            r = self.request({"print": kw})
        finally:
            if not r["ok"]:
                self._rack_until = 0.0
        return r

    def _hold(self, r: dict, key: str, value) -> dict:
        """Accepted (r): it counts until the printer reports it, for HOLD_S at most. A page opened anew in between showed the old one."""
        if r["ok"] and not r.get("lost"):
            self._held[key] = (value, time.monotonic() + HOLD_S)
        return r

    def _holds(self) -> dict:
        now = time.monotonic()
        return {k: v for k, (v, end) in list(self._held.items()) if now < end}

    def held(self, ctl: dict) -> None:
        """What was just changed, into the view of the control (_ctl_view)."""
        for key, v in self._holds().items():
            kind, _, name = key.partition(":")
            if kind in ("speed", "air_mode"):
                now = ctl.get(kind)
                ctl[kind] = v if now is not None else now
            else:
                o = next((o for o in ctl[kind] if o["key"] == name), None)
                now = o and {k: o[k] for k in v if k in o}
                if o:
                    o.update({k: v[k] for k in now})
            if now == v:        # reported: from now on its report counts alone
                self._held.pop(key, None)
        rack = ctl.get("rack")
        if time.monotonic() < self._rack_until and not (rack and rack["at"] == self._rack_to):      # on its way: see _rack_once()
            for k in ("rack", "hotends"):
                if ctl.get(k):
                    ctl[k]["ok"] = False

    def _close_error(self, err: int) -> None:
        """The window of a print error on the printer goes away, as when it is closed in Bambu Studio."""
        self.command({"system": {"sequence_id": "0", "command": "uiop", "name": "print_error", "action": "close",
                                 "source": 1, "type": "dialog", "err": "%08X" % err}})

    def answer(self, err, key) -> dict:
        """Answer the print error that stands now (err, so that an answer never reaches another one) with one of those
        hms.answers() gives, as the buttons of Bambu Studio's error window do. Once: a second tap is refused for a while."""
        from . import hms
        p, jb = self.snapshot().get("print") or {}, job(self.snapshot())
        if not self.fresh:      # just back: the error is from before, another print may run by now
            raise ValueError("The printer has not reported its state yet")
        with self._lock:
            if type(err) is not int or not err or int(_f(p.get("print_error"), 0) or 0) != err:
                raise ValueError("The printer does not ask this any more")
            if type(key) not in (int, str) or key not in hms.answers(err, self._serial or "", jb["state"], jb["at_module"]):
                raise ValueError("Invalid request")
            if self._answered[0] == err and time.time() - self._answered[1] < ANSWER_S:
                raise ValueError("The printer is already on it. Give it a moment.")
            self._answered = (err, time.time())
        hms_ = lambda c: {"command": c, "err": str(err), "param": "reserve", "job_id": str(p.get("job_id") or "0")}
        ams = lambda w: {"command": "ams_control", "param": w}
        clean = {"command": "clean_print_error", "subtask_id": str(p.get("subtask_id") or ""), "print_error": err}
        msg = {**dict.fromkeys((2, 3, 4, 12, 28), hms_("resume")), 5: hms_("stop"), 25: hms_("ignore"), 27: hms_("ignore"),
               7: ams("done"), 8: ams("resume"), 9: ams("resume"), 34: ams("resume"), 51: ams("abort"), 11: clean,
               23: {"command": "idle_ignore", "err": str(err), "type": 0}, 24: {"command": "refresh_nozzle"},
               35: {"command": "auto_stop_ams_dry"}, 54: {"command": "close_air_filt"},
               "done": ams("done"), "retry": ams("resume"), "close": clean,
               "resume": {"command": "resume", "param": ""}, "stop": {"command": "stop", "param": ""}, "hide": None}[key]
        log.info("Printer %s: error %08X answered with %s", self.pid, err, key)
        try:
            r = self.request({"print": msg}) if msg else {"ok": True, "reason": ""}
        except ValueError:
            self._answered = (0, 0.0)
            raise
        if r.get("lost"):
            return r
        if r["ok"]:
            self._close_error(err)
            self._soon = [time.time() + 1.5, time.time() + 5]
        else:
            self._answered = (0, 0.0)       # refused: another answer may go
        return r

    # moves are not answered: a refusal comes within a fraction of a second, so the button is free again after this
    def move_axis(self, axis: str, step: float, speed: int = 900) -> dict:
        """Move an axis as the device tab of Bambu Studio does (DevAxis::Ctrl_Axis). The bed: Z, -10/-1 up, 1/10 down.
        Printers with "fun" bit 38 take the JSON command "xyz_ctrl" (direction, mode 1 = 10 mm, 0 = 1 mm), the others
        relative G-code with the soft limits on. Y and Z are turned round on printers that are not CoreXY (A1)."""
        if axis not in ("X", "Y", "Z", "E"):
            raise ValueError("Unknown axis")
        with self._lock:
            p = dict(self.raw.get("print") or {})
        model = model_name(self._serial)
        if axis == "Z" and not model:       # the nozzle would go down on some where the bed goes up on others
            raise ValueError("Invalid request")
        flip = model in BED_SLINGER and axis in ("Y", "Z")
        if _fun_bit(p, 38):
            d = (1 if step > 0 else -1) * (-1 if flip else 1)
            return self.request({"print": {"command": "xyz_ctrl", "axis": axis, "dir": d, "mode": 1 if abs(step) >= 10 else 0}}, MOVE_WAIT)
        v = -step if flip else step
        return self.request({"print": {"command": "gcode_line", "param":
                             f"M211 S \nM211 X1 Y1 Z1\nM1002 push_ref_mode\nG91 \nG1 {axis}{v:.1f} F{speed}\nM1002 pop_ref_mode\nM211 R\n"}}, MOVE_WAIT)

    def go_home(self) -> dict:
        """Home all axes (Bambu Studio: "back_to_center" with "fun" bit 32, else G28)."""
        with self._lock:
            p = dict(self.raw.get("print") or {})
        return self.request({"print": {"command": "back_to_center"}} if _fun_bit(p, 32) else
                            {"print": {"command": "gcode_line", "param": "G28 \n"}}, MOVE_WAIT)

    def k_table(self) -> list:
        """The printer's flow dynamics profiles for its nozzle: [{cali_idx, name, filament_id, k}]. Asked again only when
        the printer counts a change (cali_version) or another nozzle is in."""
        with self._lock:
            p = dict(self.raw.get("print") or {})
        key = (p.get("cali_version"), nozzle_dia(p))
        if self._ktab and self._ktab[0] == key and key[0] is not None:
            return self._ktab[1]
        r = self.request({"print": {"command": "extrusion_cali_get", "filament_id": "", "nozzle_diameter": key[1]}}, 6)
        if not r["ok"]:
            raise self.refusal(r)
        if not isinstance(r.get("data"), dict):
            raise ValueError("The printer did not send its flow dynamics profiles")
        rows = []
        for f in r["data"].get("filaments") or []:
            k = _f(f.get("k_value") if isinstance(f, dict) else None, -1)
            if isinstance(f, dict) and 0 <= k <= 10 and str(f.get("cali_idx", "")).lstrip("-").isdigit():
                rows.append({"cali_idx": int(f["cali_idx"]), "name": str(f.get("name") or "")[:80],
                             "filament_id": str(f.get("filament_id") or ""), "k": round(k, 4),
                             # sent back as they are when the profile is changed or deleted
                             **{x: f[x] for x in ("setting_id", "n_coef", "extruder_id", "nozzle_id") if f.get(x) is not None}})
        self._ktab = (key, rows)
        return rows

    def k_change(self, fid: str, idx: Optional[int], name: str = "", k: float = 0, delete: bool = False) -> dict:
        """Create (idx None), change or delete a flow dynamics profile for a filament, as Bambu Studio's list of calibration
        results does. Printers with one nozzle only. The printer's table is read again afterwards: only what it says then
        counts. Returns the profile as it was before ({} for a new one)."""
        p = self.snapshot().get("print") or {}
        rows = [r for r in self.k_table() if r["filament_id"] == fid]
        old = next((r for r in rows if r["cali_idx"] == idx), None)
        if not one_nozzle(p) or not fid or idx is not None and (idx < 0 or not old):
            raise ValueError("Invalid request")
        dia = nozzle_dia(p)
        like = old or next((r for r in rows if r.get("setting_id")), {})
        noz = {"extruder_id": int(_f((old or {}).get("extruder_id"), 0) or 0), "nozzle_id": str((old or {}).get("nozzle_id") or f"HS00-{float(dia):.1f}")}
        if delete:
            msg = {"command": "extrusion_cali_del", **noz, "filament_id": fid, "cali_idx": idx, "nozzle_diameter": dia}
        else:
            name, k = " ".join(str(name or "").split()), round(k, 3)
            if not name:
                raise ValueError("Give the profile a name")
            if len(name) > 40:
                raise ValueError("The name can have 40 characters at most")
            if not 0 < k < 2:
                raise ValueError("K has to be between 0.001 and 1.999")
            if any(r["name"] == name and r is not old for r in rows):
                raise ValueError("There is a profile with this name already")
            msg = {"command": "extrusion_cali_set", "nozzle_diameter": dia, "filaments": [{
                **({"cali_idx": idx} if old else {}), "tray_id": -1, **noz, "nozzle_diameter": dia, "ams_id": 0, "slot_id": 0, "filament_id": fid,
                "setting_id": str(like.get("setting_id") or ""), "name": name, "k_value": f"{k:.6f}",
                "n_coef": f"{_f((old or {}).get('n_coef'), 0) or 0:.6f}"}]}
        r = self.request({"print": msg})
        self._ktab = None
        if not r["ok"]:
            raise self.refusal(r)
        unread = None
        for wait in K_WAITS:        # it takes a moment
            time.sleep(wait)
            self._ktab = None
            try:
                now, unread = [x for x in self.k_table() if x["filament_id"] == fid], None
            except ValueError as e:     # that answer got lost: asked again
                unread = e
                continue
            if not any(x["cali_idx"] == idx for x in now) if delete else any(x["name"] == name and abs(x["k"] - k) < .0006 for x in now):
                return old or {}
        raise unread or ValueError("The printer did not apply the change")

    @staticmethod
    def refusal(r: dict) -> Exception:
        """What to tell the user about a refused command. "ERROR STATE": a message is still open on the printer (also one
        that shows no print error, e.g. after loading the external spool), it takes nothing until that is dealt with."""
        from . import logic
        if r.get("locked"):
            return logic.InventoryError("The printer allows this only in LAN-only mode with developer mode")
        if "ERROR STATE" in str(r.get("reason") or "").upper():
            return logic.InventoryError("A message is still open on the printer. Confirm it on the printer's screen, or switch the printer off and on again. Then try once more.")
        m = re.search(r'"err_code": ?([1-9]\d*)', str(r.get("reason") or ""))        # its reason, as one of Bambu Lab's codes
        if not m:
            return logic.InventoryError("The printer refused the command")
        from . import hms, settings
        ecode = f"{int(m[1]):08X}"
        text = hms.text_of(ecode, hms._dev(r.get("serial") or ""), settings.lang()) if r.get("serial") else ""
        exc = logic.InventoryError(f"The printer refused the command: {text or ecode[:4] + '-' + ecode[4:]}")
        exc.code = ecode
        return exc

    def request(self, payload: dict, wait: float = 4, shown=None) -> dict:
        """Send a control command and wait for the printer's answer to it (matched by sequence_id): {"ok", "reason",
        "locked"}. No answer within `wait` seconds counts as ok (not every command is answered). The ground for all
        advanced control (option "lan_control"): Bambu's authorization control refuses it unless the printer runs in
        LAN-only mode with developer mode ("failed" / "mqtt message verify failed"); that is kept in state["locked"].
        "lost": the connection ended before the answer, nobody knows whether the printer took it.
        shown: for commands the H2 series carries out without an answer: True once its report says what was asked for."""
        seq = str(next(_SEQ) % 1000000000)        # COD-5: unique per command, also for two in the same millisecond
        body = next(iter(payload.values()))
        body["sequence_id"] = seq
        c = self._mqtt
        self.command(payload)
        end = time.time() + wait
        while time.time() < end:
            r = self._replies.pop(seq, None)       # each command reads only its own answer
            if r:
                r = (seq,) + r
                if not r[1].startswith("FAIL"):
                    self.state.pop("locked", None)
                    return {"ok": True, "reason": "", **({"data": r[3]} if r[3] is not None else {})}
                locked = "verify" in r[2].lower()
                if locked:
                    self.state["locked"] = True
                return {"ok": False, "reason": r[2], "locked": locked, "serial": self._serial}
            if self._mqtt is not c:
                return {"ok": True, "reason": "", "lost": True}
            time.sleep(0.2)
            if shown and time.time() > end - wait + .6 and shown(self.snapshot().get("print") or {}):      # .6: a refusal comes first
                break
        return {"ok": True, "reason": ""}

    def set_light(self, on: bool) -> None:
        """Switch the chamber light on or off (all reported lights, e.g. chamber_light and chamber_light2)."""
        mode = "on" if on else "off"
        with self._lock:
            reps = self.raw.get("print", {}).get("lights_report") or []
            nodes = [l.get("node") for l in reps if str(l.get("node", "")).startswith("chamber_light")] or ["chamber_light"]
        for node in nodes:
            self.command({"system": {"sequence_id": "0", "command": "ledctrl", "led_node": node, "led_mode": mode,
                                     "led_on_time": 500, "led_off_time": 500, "loop_times": 0, "interval_time": 0}})
        with self._lock:   # show it right away; the printer's next report confirms it
            for l in reps:
                if l.get("node") in nodes:
                    l["mode"] = mode
        self._soon = self._soon + [time.time() + 3]      # it does not answer: its full report says whether it did it
        self._changed()

    def on_change(self, res: dict) -> None:
        try:
            self._notify(self.pid, res)
        except Exception as e:      # must not end the thread that receives the reports: tried again with the next one
            self._sig = None
            self._failed("change not passed on", e)

    def _failed(self, what: str, e: Exception) -> None:
        """An error while a report is taken in, for the log: the same one at most every 10 minutes (reports come every second)."""
        if time.time() - self._logged.get(repr(e), 0) > 600:
            self._logged = {**({} if len(self._logged) > 50 else self._logged), repr(e): time.time()}
            log.error("Printer %s: %s", self.pid, what, exc_info=e)

    def _forget(self) -> None:
        """Another printer at this entry (its serial number changed): nothing of the one before counts for it."""
        with self._lock:
            self.raw, self._replies, self._gone, self._used, self._soon, self._held = {}, {}, {}, set(), [], {}
            self._sig = self._bits = self._ktab = self._sent = self._cali = self._cali_left = self.archived = self.total_min = None
            self._was_active, self._jstate, self._map_at, self._wtry = False, "", 0.0, (None, 0, 0.0)
        self.state = {k: self.state[k] for k in ("status", "detail", "offline") if k in self.state}

    def reload(self) -> None:
        self._reload.set()

    def stop(self) -> None:
        """End the thread (printer removed)."""
        self._stop = True
        self._reload.set()

    def _status(self, status: str, detail: str = "", offline: bool = False) -> None:
        if (status, detail) != (self.state.get("status"), self.state.get("detail")):
            self.state.update(status=status, detail=detail, offline=offline, seen=seen(self.pid) if offline else None)
            self.on_change({"status": status})

    def run(self) -> None:
        while not self._stop:
            self._reload.clear()
            cfg = get(self.pid)
            if cfg is None:
                self._status("off", "not set up (optional)")
                self._reload.wait(30)
                continue
            if not cfg.get("on", True):
                self.raw = {}
                self.state = {"status": "off", "detail": "switched off"}
                self.on_change({"status": "off"})
                self._reload.wait(3600)
                continue
            try:
                self._session(cfg)
            except Exception as e:
                if (self.state.get("status"), self.state.get("detail")) != ("error", str(e)[:200]):
                    log.warning("Bambu: %s", e)      # a printer that is off: once, not every 15 seconds
                self._status("error", str(e)[:200], isinstance(e, Offline))
            if self._reload.wait(15):
                continue

    def _session(self, cfg: dict) -> None:
        serial = cfg["serial"]
        self.fresh = False
        if self._serial and serial != self._serial:
            self._forget()
            self._serial = serial
        connected = threading.Event()
        lost = threading.Event()
        fail: dict = {}

        def on_connect(c, _u, _f, rc, _p=None):
            if getattr(rc, "is_failure", False) or getattr(rc, "value", rc) != 0:
                fail["msg"] = _rc_text(rc)
                lost.set()
                return
            log.debug("MQTT connected, subscribing")
            c.subscribe(f"device/{serial}/report")
            c.publish(f"device/{serial}/request", json.dumps(PUSHALL))
            c.publish(f"device/{serial}/request", json.dumps(VERSION))
            connected.set()
            printercerts.note(cfg, PORT, lambda: c.socket())

        def on_disconnect(*_a):
            lost.set()

        def on_message(_c, _u, msg):
            data = read_report(msg.payload)
            if data is None or not isinstance(data.get("print", {}), dict):
                return
            try:
                take(data)
            except Exception as e:      # paho would end the receiving thread, the printer then looked connected with its old state
                self.fresh, self._sig = False, None     # not known what it does now: nothing starts until a report says it
                self._soon = [time.time() + 10]
                self._failed("report not understood", e)

        def take(data: dict) -> None:
            # (the flow dynamics table is only an answer: it carries the nozzle somebody asked for, not the one in the printer)
            if not str((data.get("print") or {}).get("command") or "").startswith(("extrusion_cali", "get_auto_nozzle")):
                with self._lock:
                    drop_nulls(says := state_in(data))
                    merge(self.raw, says)
                    drop_gone(self.raw, says, self._gone)
                    drop_hotends(self.raw, says)
                    if len(json.dumps(self.raw)) > REPORT_MAX:      # ever new fields: no Bambu printer. From the start again
                        self.raw, self._gone = {}, {}
                        raise OverflowError(REPORT_MAX)
            if r := reply_of(data):
                self._replies[r[0]] = r[1:]
                while len(self._replies) > 50:      # answers nobody waits for (other apps' commands, late ones)
                    self._replies.pop(next(iter(self._replies)), None)
            if (data.get("print") or {}).get("ams_mapping"):
                self._map_at = time.time()
            if pr_has_state(data):
                self.fresh = True
            self._changed()

        c = _client(serial, cfg["code"], on_message, on_connect, on_disconnect)
        try:
            c.connect(cfg["ip"], PORT, keepalive=30)
        except OSError as e:
            # "connection refused" comes from a device that is on: perhaps the wrong address
            raise (ValueError if isinstance(e, ConnectionRefusedError) else Offline)(f"Printer at {cfg['ip']} not reachable ({e.strerror or e})")
        c.loop_start()
        try:
            if not connected.wait(15):
                raise ValueError(fail.get("msg") or "No response from the printer")
            self._mqtt, self._serial = c, serial
            self.state.pop("locked", None)      # developer mode may be on by now: the next command tells
            self._status("connected", f"{cfg['ip']}")
            _seen_save(self.pid)
            last_push = noted = time.time()
            while not lost.is_set() and not self._reload.is_set() and not self._stop:
                time.sleep(1)
                due = [x for x in self._soon if x <= time.time()]
                if due or time.time() - last_push > PUSHALL_EVERY:
                    self._soon = [x for x in self._soon if x > time.time()]
                    c.publish(f"device/{serial}/request", json.dumps(PUSHALL))
                    last_push = time.time()
                if time.time() - noted > 900:       # in case PixxelSpool itself is switched off meanwhile
                    noted = time.time()
                    _seen_save(self.pid)
            _seen_save(self.pid)
            if fail:
                raise ValueError(fail["msg"])
            if lost.is_set():
                raise Offline("Connection to the printer lost (switched off?)")
        finally:
            self._mqtt = None
            self.fresh = False
            c.loop_stop()
            try:
                c.disconnect()
            except Exception:
                pass

    def _changed(self) -> None:
        with self._lock:
            pr = self.raw.get("print") or {}
            heard, self._heard = self._heard, time.time()
            if self._was_active and (_other_print(self._jnow, (_task_id(pr), pr.get("subtask_name") or ""))
                                     or runs_again(_task_id(pr), self._far, job(self.raw)["progress"] or 0, self._heard - heard)):
                self._was_active = False        # another print since the connection was lost: its beginning was not seen
                self._used, self.total_min = set(), None        # perhaps it is over already
                other = True
            else:
                other = False
            # the answer to the start of this very print from here, then the printer was out of reach: still its own slots
            # (not once it was seen: the same file started again on its screen may take others)
            own = self._sent and _bare(self._sent[0]) == _bare(pr.get("subtask_name")) and self._sent[3] == self.print_no \
                and self._sent[2] <= self._map_at and time.time() - self._sent[2] <= SENT_FOR
            if not self._was_active and pr.get("ams_mapping") and time.time() - self._map_at > MAP_FRESH and not own \
                    and (other or (pr.get("gcode_state") or "").lower() in ("prepare", "running", "pause")):
                # sent once at the start of a print, so this one belongs to an earlier print (the new one was started
                # on the printer itself): better none than the wrong slots
                pr.pop("ams_mapping")
            slots, plate, path = kept_print(self.pid, job(self.raw)) if not self._jstate and pr.get("gcode_state") else ([], 0, "")
            if slots and not _mapping(pr):
                pr["ams_mapping"] = slots       # _map_at stays 0: the next print does not take them over
            ts, jb, ht = trays(self.raw), job(self.raw), ha_trays(self.raw, model_name(self._serial))
            if (left := self._calib_left()) is not None:
                jb["remaining_min"] = left
            a = (self.raw.get("print") or {}).get("ams") or {}
            bits = [a.get(k) for k in ("tray_exist_bits", "tray_read_done_bits", "tray_reading_bits", "tray_is_bbl_bits")]
            # an AMS's own power supply plugged in or out later: the slots must be sent again, nothing else changes there
            pwr = [_own_power(u) for u in _units(a)]
            # drying: on/off and the time left in steps of 5 minutes (not every minute: each change redraws the slots)
            pwr += [(d["min"] + 4) // 5 if (d := _drying(u)) else 0 for u in _units(a)]
            pwr += list((hotend_read(pr) or {}).values())     # reading the hotends again: how far it is
            pwr += list((rack_place(pr) or {}).values())
            pwr += sorted(_loaded(pr)) + sorted(ext_loaded(pr))       # the slot whose filament sits in a nozzle (load/unload)
        if jb["calibration"]:       # what the printer reports while it calibrates, whenever something of it changes
            says = {k: pr.get(k) for k in CALIB_LOG}
            if says != self._cali:
                self._cali = says
                log.info("Printer %s calibrates: %s", self.pid, ", ".join(f"{k}={v}" for k, v in says.items()))
        if bits != self._bits:
            log.debug("AMS bits (exist, read done, reading, bambu): %s", bits)
        if bits != self._bits and self._bits is not None and self._mqtt is not None:
            # a spool was inserted, removed or its tag read: fetch the full slot data right away instead of
            # waiting for the next periodic refresh (reading the tag takes a few seconds, so ask a few times)
            now = time.time()
            self._soon = [now + 1.5, now + 6, now + 15]
        self._bits = bits
        # one percent up or down: at most once a minute, a value between two numbers would load every open page anew each second
        hum, (told, at) = [t["humidity_pct"] for t in ts], self._hum
        if hum != told and (not 0 <= time.time() - at < 60 or len(hum) != len(told) or any(a != b and (a is None or b is None or abs(a - b) > 1) for a, b in zip(hum, told))):
            self._hum = hum, time.time()
        sig = json.dumps([[(t["name"], t["tray_uuid"], t["remain"], t["active"], t["humidity"], t["type"], t["color"], t["cali_idx"], t["k"])
                           for t in ts], self._hum[0], bits, pwr, jb["state"], int(jb["progress"] or 0), jb["errors"], jb["print_error"], jb["skipped"], left, feeding(pr)])
        active = jb["state"] in ("prepare", "running", "pause")
        if active and not self._was_active:
            # a new print: read its file again even if it has the same id as the last one (#189: a local print of the
            # same file again, perhaps with other slots)
            self.print_no += 1
            self.state.pop("weights_task", None)
            self._wtry = (None, 0, 0.0)
            self._used = set()
            self.total_min, self._sure, self._again, self._plate = None, False, False, 0
            if self._sent and time.time() - self._sent[2] > SENT_FOR:
                self._sent = None       # that one is long over: the same name again came from elsewhere
            self.archived = None        # COD-3: the file of the last print is not this one's (same name, not archived)
        if plate and not self._sent:
            self._sent = (jb["name"], plate, 0.0, self.print_no - 1, path)        # 0.0: long ago, so the next print does not take it over
        if self._was_active and jb["state"] in ("finish", "failed"):
            self._map_at = 0.0      # its slots go with it, however short it was: the next one from the printer's screen may take others
        if not self._was_active or _task_id(pr):        # nothing said for a moment: the one before stays known, to tell the next one from it
            self._jnow = (_task_id(pr), pr.get("subtask_name") or "")
        self._was_active, self._far = active, jb["progress"] or 0
        if jb["state"] == "running" and self._jstate in ("prepare", "slicing") and not self._sure:
            # a file of the same name from an earlier print may have been on the printer until the new one had arrived
            self._again, self._wtry = True, (None, 0, 0.0)
        if active and (jb["progress"] or 0) <= 2 and jb["mapping"] and self._read_map and jb["mapping"] != self._read_map \
                and self.state.get("weights_task") == jb["task"]:
            # the slots came after the start of the print, the file was read with those of the print before
            self.state.pop("weights_task", None)
            self._wtry = (None, 0, 0.0)
        self._jstate = jb["state"]
        left, done = jb["remaining_min"] or 0, jb["progress"] or 0
        if jb["state"] == "running" and left > 0:       # while preparing it may still be the value of the last print
            if done <= 2:
                self.total_min = left
            elif self.total_min is None and done < 90:
                self.total_min = left / (1 - done / 100)
        if jb["state"] == "running" and (jb["progress"] or 0) >= 1:     # before that the last print's slot may still show
            self._used |= {t["name"] for t in ts if t["active"]}
        retry = self._wtry[0] == jb["task"] and 0 < self._wtry[1] <= len(WEIGHT_WAITS)
        if active and jb["task"] and jb["name"] and not jb["two_d"] and not jb["calibration"] and not self._fetching \
                and (self.state.get("weights_task") != jb["task"] or retry or self._again) \
                and not (self._wtry[0] == jb["task"] and time.time() < self._wtry[2]):
            self._fetching, self._again = True, False
            threading.Thread(target=self._fetch_weights, args=(dict(jb),), daemon=True).start()
        if self.fresh and sig != self._sig:      # a change that came before the first full report lacks the other slots
            log.debug("Printer %s: job %s %s %%, trays %s", self.pid, jb["state"], int(jb["progress"] or 0),
                      "; ".join(f'{t["name"]} {t["type"] or "-"} {t["color"] or ""} {t["remain"]} % uuid {(t["tray_uuid"] or "")[:8]}' for t in ts))
            self._sig = sig
            # a full report has arrived: printers without an AMS report an empty unit list, the external
            # holder is then all there is (_direct in api/machines.py)
            self.state.update(trays=ht, job=jb, ams_known=isinstance(a.get("ams"), list))
            self.on_change({"trays": True})

    def _fetch_weights(self, jb: dict) -> None:
        from . import printerfiles
        no = self.print_no
        try:
            cfg, info, early = get(self.pid), {}, jb["state"] == "prepare"
            w = printerfiles.job_weights(cfg, jb["name"], jb["plate"], jb["mapping"], early=early,
                            loaded=self._trays(), used=set(self._used), info=info, jb=jb, sent=self._sent_plate(jb),
                            path=self._sent_path(jb)) if cfg else {}
            if no != self.print_no:     # the next print runs by now, perhaps the same file from another slot: read for that one
                return
            fits = printerfiles.same_time(jb["remaining_min"], info.get("minutes"))
            if early and jb["remaining_min"] and info.get("minutes") and not fits:
                raise printerfiles.NotYet("the file of this name is another print (%d min, the printer says %d)"
                             % (info["minutes"], jb["remaining_min"]))
            self._sure = fits or not early
            if info.get("png") and (fits or not early):
                from . import stats
                stats.save_thumb(jb["task"] or jb["name"], jb["name"], *info["png"])
            if fits or not early:
                self._plate = info.get("sure") or self._plate
                self._archive(jb, cfg, info)
            self.state.update(weights=w, weights_task=jb["task"], weights_name=jb["name"], weights_from=None,
                              weights_fils=info.get("fils") or {})
            self._read_map = jb["mapping"]
            self._wtry = (jb["task"], 0, 0.0)      # read: no more attempts for this job
            log.info("Print file %s: %s", jb["name"], w)
            self.on_change({"weights": True})
        except Exception as e:
            # #188: at the start of a cloud print the file is still downloading (NotYet), and while printing the FTP
            # sometimes times out: one budget of attempts over a few minutes for both
            if no != self.print_no:
                return
            n = (self._wtry[1] if self._wtry[0] == jb["task"] else 0) + 1
            if self.state.get("weights_task") != jb["task"] or not self.state.get("weights"):
                self._earlier(jb)    # meanwhile the amounts of an earlier print of the same file (even for a short print)
            if n <= len(WEIGHT_WAITS):
                self._wtry = (jb["task"], n, time.time() + WEIGHT_WAITS[n - 1])
                log.info("Print file %s (attempt %d): %s, trying again", jb["name"], n, e or repr(e))
            else:
                self._wtry = (jb["task"], n, 0.0)
                log.warning("Print file %s: %s", jb["name"], e or repr(e))
        finally:
            self._fetching = False

    def _trays(self) -> list:
        with self._lock:
            return trays(self.raw)

    def _archive(self, jb: dict, cfg: dict, info: dict) -> None:
        """The print file into the print archive; self.archived then names it for the print's record."""
        from . import archive
        data, m = info.pop("data", None), model_name(cfg.get("serial") or "")
        try:
            sha = archive.keep(data, getattr(data, "path", "") or jb["name"], "Bambu Lab " + m if m else "")
        except Exception as e:
            log.info("Print archive: %s", e)
            return
        if sha:
            self.archived = {"task": jb["task"], "name": jb["name"], "sha": sha, "plate": info.get("plate") or jb["plate"]}

    def plate_now(self) -> int:
        """The plate of the running print, 0 when it is not known (yet)."""
        jb = job(self.snapshot())
        return self._plate or self._sent_plate(jb) or (jb["plate"] if jb["plate_known"] else 0)     # said at the start, its file is read later

    def sent_now(self) -> tuple:
        """(plate, path of the file) of the running print to keep over a restart, see kept_print()."""
        return self.plate_now(), self._sent_path(job(self.snapshot()))

    def _sent_plate(self, jb: dict) -> int:
        """The plate PixxelSpool started this job with, 0 when it was started elsewhere."""
        return self._sent[1] if self._sent and _bare(self._sent[0]) == _bare(jb["name"]) else 0

    def _sent_path(self, jb: dict) -> str:
        """Where the file of this job lies on the printer, when PixxelSpool sent it for this very print, else "": one of the same
        name can lie in the printer's cache."""
        s = self._sent
        return s[4] if s and len(s) > 4 and self.print_no - s[3] == 1 and _bare(s[0]) == _bare(jb["name"]) else ""

    def start_print(self, remote: str, name: str, plate: int, ams_mapping: list, ams_mapping2: list,
                    level="auto", timelapse: bool = False, flow="auto", info: Optional[dict] = None, picked: Optional[dict] = None) -> dict:
        """Print a file on the printer's SD card (remote: its path there), as Bambu Studio does in the LAN (startcmd):
        plate, the slot of each filament (see archive.mapping), calibration before the print ("auto", "on", "off") and
        timelapse. info: startcmd.plate() of the file, picked: {filament id: slot}. {"ok", "reason", "locked"}.
        An error the printer still shows (e.g. of a print that did not start) is cleared first, else it answers "ERROR STATE"."""
        from . import startcmd
        model, info = model_name(self._serial or ""), info or {}
        level, flow = startcmd.mode(level, model), startcmd.mode(flow, model)
        with self._lock:
            state = json.loads(json.dumps(self.raw.get("print") or {}))
        err = int(_f(state.get("print_error"), 0) or 0)
        if err:
            self.command({"print": {"sequence_id": "0", "command": "clean_print_error", "subtask_id": "", "print_error": err}})
            self._close_error(err)
            time.sleep(1.5)
        nozzles = None
        ask = startcmd.question(state, info, picked or {}, startcmd.MODES[flow])
        if ask:
            r = self.request(ask, 8)
            nozzles = startcmd.answer(r.get("data"), state, info) if r["ok"] else None
            log.info("Printer %s: hotend of each filament: %s", self.pid, nozzles or "no usable answer (%s), the printer chooses" % (r["reason"] or r.get("data")))
        payload = startcmd.command(model, remote, name, plate, ams_mapping, ams_mapping2, level, flow, timelapse, info, nozzles)
        log.info("Printer %s: print %s, plate %d, slots %s%s", self.pid, payload["print"]["url"], plate, ams_mapping,
                 ", error %08X cleared first" % err if err else "")
        self._sent = (name, int(plate), time.time(), self.print_no, remote)      # the A1 does not say which plate it prints
        r = self.request(payload, 8)
        if not r["ok"]:
            self.not_begun()
        return r

    def not_begun(self) -> None:
        """The print started here last was refused, or the printer never began it: one of this name that begins now may be another file."""
        self._sent = self._sent and self._sent[:4]

    def read_late(self, task: str) -> bool:
        """The print is over and its file was never read: the file is still on the printer, which is no longer busy.
        True = state now holds the amounts of this job."""
        from . import printerfiles
        jb = job(self.snapshot())
        cfg = get(self.pid)
        if not cfg or not jb["name"] or (jb["task"] or jb["name"]) != task or jb["state"] not in ("finish", "failed", "idle"):
            return False
        info: dict = {}
        try:
            w = printerfiles.job_weights(cfg, jb["name"], jb["plate"], jb["mapping"], loaded=self._trays(), used=set(self._used), info=info, jb=jb,
                            sent=self._sent_plate(jb), path=self._sent_path(jb))
        except Exception as e:
            log.info("Print file %s (after the print): %s", jb["name"], e)
            return False
        if info.get("png"):
            from . import stats
            stats.save_thumb(jb["task"] or jb["name"], jb["name"], *info["png"])
        self._archive(jb, cfg, info)
        if not w or job(self.snapshot())["task"] != jb["task"]:
            return False
        log.info("Print file %s (after the print): %s", jb["name"], w)
        self.state.update(weights=w, weights_task=jb["task"], weights_name=jb["name"], weights_from=None,
                              weights_fils=info.get("fils") or {})
        self.on_change({"weights": True})
        return True

    def _earlier(self, jb: dict) -> None:
        """#189: the print file can't be read (yet); the same file printed on this printer before (finished, with
        amounts per slot) gives the amounts. Amounts entered by hand name the spool, not the slot: its AMS slot on
        this printer stands in. A print whose slots or duration don't match what the printer reports now is not the
        same print (a changed model often keeps its file name)."""
        from . import printerfiles
        w, when = {}, None
        try:
            with db.session() as conn:
                # #192: matched by the file name (the shown name may be the user's own); older prints only have the name
                rows = conn.execute("SELECT ts, detail, minutes FROM prints WHERE (file IN (?, ?, ?, ?) OR (file IS NULL AND name = ?)) "
                                    "AND state = 'finish' AND grams > 0 AND (printer = ? OR printer IS NULL) ORDER BY ts DESC LIMIT 10",
                                    (jb["name"], b := _bare(jb["name"]), b + ".gcode.3mf", b + ".3mf", jb["name"], name_of(self.pid) or None)).fetchall()
                for r in rows:
                    if not printerfiles.same_time(self.total_min, r["minutes"]):
                        continue
                    cand, ok = {}, True
                    for d in json.loads(r["detail"] or "[]"):
                        g, slot = float(d.get("grams") or 0), d.get("slot")
                        if g <= 0:
                            continue
                        if not slot and d.get("spool_id"):
                            sp = conn.execute("SELECT ams_slot FROM spools WHERE id = ? AND (printer_id = ? OR printer_id IS NULL)",
                                              (d["spool_id"], self.pid)).fetchone()
                            slot = sp["ams_slot"] if sp else None
                        if not slot:
                            ok = False
                            break
                        cand[slot] = round(cand.get(slot, 0) + g, 2)
                    if ok and cand and (not jb.get("slots") or set(cand) == set(jb["slots"])):
                        w, when = cand, r["ts"]
                        break
        except Exception as e:
            log.info("Earlier print of %s: %s", jb["name"], e)
        if w:
            log.info("Print file %s: amounts from the print of %s: %s", jb["name"], when, w)
        self.state.update(weights=w, weights_task=jb["task"], weights_name=jb["name"], weights_from=when, weights_fils={})
        if w:
            self.on_change({"weights": True})

    def snapshot(self) -> dict:
        with self._lock:
            raw = copy.deepcopy(self.raw)
            left = self._calib_left()
        if left is not None:
            raw["print"]["mc_remaining_time"] = left
        return raw

    def _calib_left(self) -> Optional[int]:
        """Minutes left of a running calibration, None when none runs: the printer (seen on an A1) reports the whole time
        from the first to the last minute, so it is counted down here until it reports another one. At least 1 while it runs."""
        jb, now = job(self.raw), time.monotonic()
        said = jb["remaining_min"]
        if not jb["calibration"] or jb["state"] not in BUSY or not said:
            self._cali_left = None
            return None
        c = self._cali_left
        if c is None or c["said"] != said:
            c = self._cali_left = {"said": said, "left": float(said), "at": now}
        if jb["state"] == "running":
            c["left"] -= (now - c["at"]) / 60
        c["at"] = now
        return max(1, math.ceil(c["left"]))


class MockPrinter(BambuThread):
    """Simulated printer for the test instance (FILAMENT_MOCK=1): replays a saved state from
    data/mock-printer-<id>.json or data/mock-printer.json and slowly advances the print progress."""

    def run(self) -> None:
        while not self._stop:
            self._reload.clear()
            cfg = get(self.pid) or next((p for p in printers() if p["id"] == self.pid), None)
            if cfg is None or not cfg.get("on", True):
                self.raw = {}
                self.state = {"status": "off", "detail": "switched off" if cfg else "not set up (optional)"}
                self.on_change({"status": "off"})
                self._reload.wait(3600)
                continue
            for f in (db.DATA_DIR / f"mock-printer-{self.pid}.json", db.DATA_DIR / "mock-printer.json"):
                if f.exists():
                    with self._lock:
                        self.raw = json.loads(f.read_text(encoding="utf-8"))
                    break
            self._serial = cfg.get("serial") or ""
            self.fresh = bool((self.raw.get("print") or {}).get("gcode_state"))
            self._status("connected", cfg.get("ip") or "")
            self._changed()
            while not self._reload.wait(10) and not self._stop:
                with self._lock:
                    pr = self.raw.setdefault("print", {})
                    if pr.get("gcode_state") == "RUNNING":
                        pr["mc_percent"] = min(100, int(pr.get("mc_percent") or 0) + 1)
                self._changed()

    def command(self, payload: dict) -> None:
        pass

    def k_table(self) -> list:
        return self.raw.get("_mock_ktab") or []

    def _fetch_weights(self, jb: dict) -> None:
        self.state.update(weights=self.raw.get("_mock_weights") or {}, weights_task=jb["task"], weights_name=jb["name"])
        self._fetching = False
        self.on_change({"weights": True})
