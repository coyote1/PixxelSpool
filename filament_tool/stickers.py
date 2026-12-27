"""NFC stickers (NTAG213, 215, 216) that open something in PixxelSpool, on a reader and with a phone.

A sticker belongs to a spool or to a color sample (table stickers, product_id). It is the only tag of a spool without a
Bambu tag (spools.tray_uid is "NFC-<UID>"); one with a Bambu tag, which nobody can write on, can have it as well, for
phones (stickers.spool_id, own_tag). Readers know it by its fixed UID. For phones a link is written onto it, the same one as in the QR codes of
the labels: #spool=12 or #color=5. The reader the sticker lies on writes it (fetch), and says how it went (written).
A sticker linked before there were links gets its own the next time it is placed (renew). What a maker stored on the tag
of a spool stays (foreign).
"""
from __future__ import annotations

import ipaddress
import logging
import sqlite3
import threading
import time
from typing import Callable, Optional
from urllib.parse import urlsplit

from . import db, host, logic, settings, wireless_reader
from .live import broadcast

log = logging.getLogger("stickers")
WAIT_S = 90             # how long the next sticker belongs to what was asked for, and a link waits for its sticker
AGAIN_S = 9             # a reader tries for 8 s: not handed out again before
SEEN_S = 600            # a sticker read this long ago may still lie there
NO_LINK = "-"           # stickers.url: it can't be written, not tried again by itself
MAX_URL = 130           # an NTAG213 holds 144 bytes

_lock = threading.Lock()
_order: dict = {}       # the next sticker placed belongs to this: {"what": "spool"|"color", "id", "url", "until"}
_jobs: dict = {}        # UID -> its link that is to be written: the same, plus "sent" and "src"
port = 0                # PixxelSpool's own, once a page was opened (api/live.py): for the link when only a USB reader is there
_seen: dict = {}        # reader ("usb" or the id of a wireless one) -> (UID, when) of the sticker read last


# ---------------------------------------------------------------- what is on the sticker

_PREFIX = {"http://www.": 1, "https://www.": 2, "http://": 3, "https://": 4}


def ndef(url: str) -> bytes:
    """The user memory of an NTAG from page 4 on: one NDEF message with one link, filled up to whole pages."""
    code, rest = next(((c, url[len(p):]) for p, c in _PREFIX.items() if url.startswith(p)), (0, url))
    body = bytes([code]) + rest.encode("utf-8")
    if len(body) > MAX_URL:
        raise ValueError(len(body))
    record = bytes([0xD1, 0x01, len(body), 0x55]) + body       # one short record, well known type "U"
    out = bytes([0x03, len(record)]) + record + b"\xFE"
    return out + bytes(-len(out) % 4)


def foreign(first: bytes) -> bool:
    """Pages 4 to 7 hold something that is neither nothing nor a link: what a maker stored for its own devices."""
    if not any(first):
        return False
    at = 5 if first[:2] == b"\x01\x03" else 0       # a new NTAG213 begins with a lock control entry
    kind, size, head, typelen, letter = first[at], first[at + 1], first[at + 2], first[at + 3], first[at + 5]
    if kind == 0xFE or kind == 0x03 and (size == 0 or head == 0xD0):
        return False
    return not (kind == 0x03 and head & 0x17 == 0x11 and typelen == 1 and letter == 0x55)


def covers(now: bytes) -> bool:
    """The pages the link would go onto hold a maker's data further back, behind an empty beginning or a link (ELEGOO: from
    page 16 on). What is left there of a longer link from before is only text."""
    at = 5 if now[:2] == b"\x01\x03" else 0
    end = at + 2 + now[at + 1] if now[at] == 0x03 else 0
    return any(b and b != 0xFE and not 0x20 <= b < 0x7F for b in now[max(16, end):])


def write(data: bytes, read: Callable[[int], bytes], put: Callable[[int, bytes], None]) -> str:
    """Write it with a reader on this computer: read(page) gives 16 bytes, put(page, 4 bytes) raises when it is refused.
    The same as in the firmware (bambu_pn532.cpp): only the user memory, its first page last, then read again."""
    head = read(0)
    if head[12] != 0xE1:
        return "format"
    if len(data) > head[14] * 8:
        return "size"
    if head[10] or head[11] or head[15] & 0x0F:
        return "locked"
    if foreign(read(4)) or covers(b"".join(read(4 + i // 4) for i in range(0, len(data), 16))[:len(data)]):
        return "used"
    put(4, b"\x03\x00\xFE\x00")
    for i in range(4, len(data), 4):
        put(4 + i // 4, data[i:i + 4])
    put(4, data[:4])
    back = b"".join(read(4 + i // 4) for i in range(0, len(data), 16))
    return "ok" if back[:len(data)] == data else "moved"


# ---------------------------------------------------------------- the next sticker

def expect(what: str, ref: int, url: str) -> dict:
    """The next sticker placed on a reader belongs to this spool or color."""
    with _lock:
        _order.clear()
        _order.update(what=what, id=ref, url=url, until=time.time() + WAIT_S)
    return {"waiting": True, "seconds": WAIT_S}


def cancel() -> None:
    with _lock:
        _order.clear()


def waiting(uid: str = "") -> bool:
    """A sticker is expected (this one: also when only its link is to be written)."""
    now = time.time()
    job = _jobs.get(uid) or {}
    return now < _order.get("until", 0) or not job.get("auto") and now < job.get("until", 0)


def take() -> Optional[dict]:
    with _lock:
        o = dict(_order) if time.time() < _order.get("until", 0) else None
        _order.clear()
    return o


# ---------------------------------------------------------------- a sticker beside a Bambu tag

def bind_spool(conn: sqlite3.Connection, uid: str, spool_id: int) -> dict:
    if conn.execute("SELECT 1 FROM spools WHERE tray_uid = ?", ("NFC-" + uid,)).fetchone():
        raise logic.InventoryError("This tag already belongs to another spool")
    sp = logic.get_spool(conn, spool_id)
    conn.execute("INSERT OR REPLACE INTO stickers (uid, spool_id) VALUES (?, ?)", (uid, spool_id))
    return sp


def elsewhere(conn: sqlite3.Connection, uid: str, what: str, ref: int) -> bool:
    """This sticker is on another color sample, or beside the Bambu tag of another spool."""
    r = conn.execute("SELECT s.id AS spool, p.id AS color FROM stickers t LEFT JOIN spools s ON s.id = t.spool_id AND s.tray_uid IS NOT NULL "
                     "LEFT JOIN products p ON p.id = t.product_id WHERE t.uid = ?", (uid,)).fetchone()
    return r is not None and any(r[k] and (k, r[k]) != (what, ref) for k in ("spool", "color"))


def own_tag(tag: dict) -> dict:
    """Read beside a Bambu tag: goes on as the tag of its spool."""
    if not tag.get("plain"):
        return tag
    with db.session() as conn:
        r = conn.execute("SELECT s.tray_uid FROM stickers t JOIN spools s ON s.id = t.spool_id WHERE t.uid = ?", (tag["uid"],)).fetchone()
    return {**tag, "tray_uid": r["tray_uid"]} if r and r["tray_uid"] else tag


# ---------------------------------------------------------------- color samples

def sample(conn: sqlite3.Connection, uid: str) -> Optional[dict]:
    """The color this sticker is the sample of, and where its spools are."""
    r = conn.execute("SELECT p.*, l.name AS line, l.brand FROM stickers t JOIN products p ON p.id = t.product_id "
                     "JOIN lines l ON l.id = p.line_id WHERE t.uid = ?", (uid,)).fetchone()
    if r is None:
        return None
    rows = conn.execute(logic.SPOOL_SELECT + " WHERE s.product_id = ? AND s.status != 'empty' ORDER BY s.id", (r["id"],)).fetchall()
    return {"kind": "sample", "tag": None, "product": dict(r), "count": len(rows),
            "at": next(({k: x[k] for k in ("ams_slot", "slot_id")} for x in rows if x["ams_slot"] or x["slot_id"]), None)}


def bind_color(conn: sqlite3.Connection, uid: str, product_id: int) -> None:
    if conn.execute("SELECT 1 FROM spools WHERE tray_uid = ?", ("NFC-" + uid,)).fetchone():
        raise logic.InventoryError("This tag already belongs to another spool")
    if conn.execute("SELECT 1 FROM products WHERE id = ?", (product_id,)).fetchone() is None:
        raise logic.InventoryError("Color not found")
    conn.execute("INSERT INTO stickers (uid, product_id) VALUES (?, ?) ON CONFLICT(uid) DO UPDATE SET "
                 "product_id = excluded.product_id, spool_id = NULL, url = ''", (uid, product_id))


def drop(uid: str) -> None:
    """Its link is not to be written any more: it is unlinked."""
    with _lock:
        _jobs.pop(uid, None)


def forget(conn: sqlite3.Connection, uid: str) -> None:
    drop(uid)
    conn.execute("DELETE FROM stickers WHERE uid = ?", (uid,))


def of_color(conn: sqlite3.Connection, product_id: int) -> list:
    return [_entry(conn, r["uid"])
            for r in conn.execute("SELECT uid FROM stickers WHERE product_id = ? ORDER BY rowid", (product_id,)).fetchall()]


def link_of(conn: sqlite3.Connection, uid: str) -> str:
    r = conn.execute("SELECT url FROM stickers WHERE uid = ?", (uid,)).fetchone()
    return r["url"] if r and r["url"] != NO_LINK else ""


def _entry(conn: sqlite3.Connection, uid: str, missing: bool = False) -> dict:
    """One sticker for the pages. missing: it was linked, but its link for phones is not on it yet."""
    r = conn.execute("SELECT url FROM stickers WHERE uid = ?", (uid,)).fetchone()
    return {"uid": uid, "url": link_of(conn, uid), **({"missing": True} if missing or r and not r["url"] else {})}


def of_spool(conn: sqlite3.Connection, sp: dict) -> list:
    tray = sp["tray_uid"] or ""
    uids = [tray[4:]] if tray.startswith("NFC-") else [r["uid"] for r in conn.execute(
        "SELECT uid FROM stickers WHERE spool_id = ? ORDER BY rowid", (sp["id"],))]
    return [_entry(conn, u, bool(sp.get("link_missing"))) for u in uids]


def went_to(conn: sqlite3.Connection, spool_id: int) -> Optional[int]:
    """The spool the sticker of this empty one is on now, while the link written on it is still the old one."""
    r = conn.execute("SELECT s.id FROM stickers t JOIN spools s ON s.tray_uid = 'NFC-' || t.uid JOIN spools o ON o.id = ? "
                     "WHERE o.status = 'empty' AND s.id != o.id AND t.url LIKE '%#spool=' || o.id ORDER BY s.id DESC LIMIT 1", (spool_id,)).fetchone()
    return r["id"] if r else None


# ---------------------------------------------------------------- the link for phones

def queue(uid: str, what: str, ref: int, url: str, auto: bool = False, there: bool = True) -> None:
    """This link belongs on this sticker: written as soon as it lies on a reader (or right away, if it still does).
    auto: nobody asked for it. there: it was on a reader just now, so not finding it there means that it was taken away."""
    with _lock:
        _jobs[uid] = {"what": what, "id": ref, "url": url, "until": time.time() + WAIT_S, "sent": 0.0, "src": "", "there": there, **({"auto": True} if auto else {})}


def again(uid: str, has: dict, what: str, ref: int) -> dict:
    """Write a sticker of this spool or color again (has: api, "url" and "stickers")."""
    if uid not in [s["uid"] for s in has["stickers"]]:
        raise logic.InventoryError("Invalid tag")
    queue(uid, what, ref, has["url"], there=False)
    return {"waiting": True, "seconds": WAIT_S}


def _by_number(url: str) -> bool:
    """Does this address name the computer by its number (192.168.…), not by a name?"""
    try:
        ipaddress.ip_address(urlsplit(url).hostname or "")
        return True
    except ValueError:
        return False


def _base(conn: sqlite3.Connection, seen_at: Optional[str]) -> str:
    """The address for a link nobody asked for: as in the link written last, else where the reader reaches PixxelSpool.
    The number of the computer in that link may be an old one (moved, or the router gave out another): the reader knows it."""
    r = conn.execute("SELECT url FROM stickers WHERE url LIKE 'http%#%' ORDER BY rowid DESC LIMIT 1").fetchone()
    if r and not (seen_at and _by_number(r["url"]) and _by_number(seen_at)):
        return r["url"].partition("#")[0]
    if seen_at is None:         # a name nobody has opened PixxelSpool at yet: no link rather than a guessed one
        return ""
    if not seen_at and port and not (ip := host.lan_ip()).startswith("127."):
        seen_at = f"http://{ip}" + (f":{port}" if port != 80 else "") + "/"
    return seen_at


def renew(uid: str, seen_at: Optional[str] = "") -> None:
    """A sticker of a spool or color that has no link for phones yet, or the one of a spool before, lies on a reader: it gets its own now.
    seen_at: the address this reader reaches PixxelSpool on."""
    if time.time() < _jobs.get(uid, {}).get("until", 0) or not settings.load().get("setup_done"):
        return
    with db.session() as conn:
        t = conn.execute("SELECT product_id, spool_id, url FROM stickers WHERE uid = ?", (uid,)).fetchone()
        if t and t["url"] == NO_LINK:
            return
        s = conn.execute("SELECT id FROM spools WHERE (tray_uid = ? OR id = ?) AND status != 'empty'",
                         ("NFC-" + uid, t["spool_id"] if t else None)).fetchone()
        what, ref = ("spool", s["id"]) if s else ("color", t["product_id"] if t else None)
        if t and (not ref or t["url"].endswith(f"#{what}={ref}")):       # else it still opens the spool it was on before
            return
        base = _base(conn, seen_at) if ref else ""
    if base:
        queue(uid, what, ref, f"{base}#{what}={ref}", auto=True)


def pending(uid: str) -> bool:
    """Its link is still to be written."""
    return time.time() < _jobs.get(uid, {}).get("until", 0)


def _tell(job: dict, state: str) -> None:
    broadcast({"type": "sticker", "what": job["what"], "id": job["id"], "state": state})


def placed(source: str, uid: str) -> None:
    _seen[source] = (uid, time.time())
    if job := _jobs.get(uid):
        job.pop("away", None)
        job["there"] = True


def _still_its(uid: str, job: dict) -> bool:
    """Is this sticker still on what its link is for? It may have been unlinked since, or be on something else."""
    with db.session() as conn:
        if job["what"] == "spool" and conn.execute("SELECT 1 FROM spools WHERE id = ? AND tray_uid = ?", (job["id"], "NFC-" + uid)).fetchone():
            return True
        r = conn.execute("SELECT spool_id, product_id FROM stickers WHERE uid = ?", (uid,)).fetchone()
        return bool(r) and r["spool_id" if job["what"] == "spool" else "product_id"] == job["id"]


def fetch(source: str, uid: str = "", able: bool = True) -> Optional[tuple]:
    """(UID, what to write) for the sticker on this reader; uid: just read, else the one it read last. able: this reader
    can write (a wireless one with older firmware can't)."""
    now = time.time()
    if not uid:
        last, at = _seen.get(source, ("", 0.0))
        uid = last if now - at < SEEN_S else ""
    if (job := _jobs.get(uid)) and not _still_its(uid, job):
        with _lock:
            if _jobs.get(uid) is job:
                _jobs.pop(uid)
    with _lock:
        for k in [k for k, j in _jobs.items() if now >= j["until"]]:
            _jobs.pop(k)
        job = _jobs.get(uid)
        if not job or now - job["sent"] < AGAIN_S:
            return None
        if able:
            job.update(sent=now, src=source)
        else:
            _jobs.pop(uid)
    if not able:
        with db.session(write=True) as conn:        # as a sticker from before there were links: nothing the pages say is missing
            conn.execute("DELETE FROM stickers WHERE uid = ? AND url = '' AND product_id IS NULL AND spool_id IS NULL", (uid,))
        if not job.get("auto"):
            _tell(job, "old")
        return None
    try:
        return uid, ndef(job["url"])
    except ValueError:
        written(source, uid, "size")
        return None


def away(source: str, uid: str = "", lost: bool = False) -> None:
    """The sticker was taken off this reader before its link was on it (lost: the reader had it): the pages say so, once. One that
    is only expected is no news."""
    if not _jobs:
        return
    uid = uid or _seen.get(source, ("", 0.0))[0]
    with _lock:
        job = _jobs.get(uid)
        if not job or job.get("away") or time.time() >= job["until"] or not lost and _seen.get(source, ("",))[0] != uid:
            return
        job["there"] = job["there"] or lost
        if not job["there"]:
            return
        job.update(away=True, until=time.time() + WAIT_S)
    if job.get("auto"):         # nobody waits for it, unless the sticker has never had one
        with db.session() as conn:
            if not (r := conn.execute("SELECT url FROM stickers WHERE uid = ?", (uid,)).fetchone()) or r["url"]:
                return
    _tell(job, "away")


def written(source: str, uid: str, result: str) -> None:
    """How it went. Moved or taken away: it stays in the queue, the next try comes with the next scan."""
    if result in ("away", "lost"):      # the reader goes on waiting for it
        return away(source, uid, result == "lost")
    with _lock:
        job = _jobs.get(uid)
        if not job or job["src"] != source:
            return
        if result in ("moved", "gone"):
            job["sent"] = 0.0
        else:
            _jobs.pop(uid)
    if result not in ("moved", "gone"):
        with db.session(write=True) as conn:
            if result != "ok":
                conn.execute("UPDATE stickers SET url = ? WHERE uid = ? AND url = ''", (NO_LINK, uid))
                if job["what"] == "spool":
                    conn.execute("INSERT OR IGNORE INTO stickers (uid, url) VALUES (?, ?)", (uid, NO_LINK))
            elif job["what"] == "color":
                conn.execute("UPDATE stickers SET url = ? WHERE uid = ? AND product_id = ?", (job["url"], uid, job["id"]))
            elif conn.execute("UPDATE stickers SET url = ? WHERE uid = ? AND spool_id = ?", (job["url"], uid, job["id"])).rowcount:
                pass
            elif conn.execute("SELECT 1 FROM spools WHERE id = ? AND tray_uid = ?", (job["id"], "NFC-" + uid)).fetchone():
                conn.execute("INSERT OR REPLACE INTO stickers (uid, url) VALUES (?, ?)", (uid, job["url"]))     # the last one (_base)
    log.info("Sticker %s: %s", uid, result)
    if result == "gone" or result == "moved" and job.get("auto"):
        away(source, uid)
    else:
        _tell(job, result if result in ("ok", "moved", "used") else "refused")


def for_wireless(reader: dict, uid: str = "") -> dict:
    """What the answer to a scan (uid) or a hello of this reader holds."""
    got = fetch(reader["id"], uid, wireless_reader.writes_stickers(reader))
    return {"write_uid": got[0], "write": got[1].hex()} if got else {}
