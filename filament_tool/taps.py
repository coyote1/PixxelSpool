"""The buttons below messages on the phone and the watch (Home Assistant's companion app, hapush.py) and what a tap does.

A button has a random name; what it stands for is kept here (data/taps.json) for DAYS. Home Assistant tells about every tap
to everybody who listens (habuttons.py): a name that was not given out here is somebody else's, also one of a second
PixxelSpool. Whatever a button is for is looked at again when it is tapped: a spool may be in the AMS again or lie in
another slot by then, somebody else may have been faster. No button moves, starts or stops a printer.
"""
from __future__ import annotations

import logging
import re
import secrets
import threading
import time

from . import actions, db, hapush, jsonfile, live, logic, notices, push, settings

log = logging.getLogger("taps")
PATH = db.DATA_DIR / "taps.json"
NAME = re.compile(r"PIXXELSPOOL_([0-9A-F]{24})(?:_([0-9A-F]{6}))?")
DAYS = 2                # a button works this long
KEEP_DAYS = 14          # its name is known this long, for an answer to a late tap
MOST = 400
TWICE_S = 60            # a second tap within this time is the same one
TOGETHER_H = 12         # "All put back": the spools taken out within this many hours
EARLY_S = 120           # the build plate is confirmed so long before the print starts: the tap itself never starts one
_lock = threading.RLock()

BACK, ALL, QUIET, PLATE = "Back in its slot", "All {0} put back", "Don't remind me again", "It is empty"
OLD = "This message is out of date. Please look in PixxelSpool."
FAILED = "That did not work. Please try again."
TAKEN = "Taken out of the AMS: {0} goes back to slot {1}"


def _load() -> dict:
    return {k: e for k, e in jsonfile.load(PATH).items() if isinstance(e, dict) and "kind" in e and "until" in e}


def _offer(kind: str, key: str, **what) -> str:
    """A new button. key: the message it is below."""
    with _lock:
        now, name = time.time(), secrets.token_hex(12).upper()
        d = {k: e for k, e in _load().items() if e["until"] > now - KEEP_DAYS * 86400}
        d[name] = {"kind": kind, "key": key, "until": now + DAYS * 86400, **what}
        jsonfile.save(PATH, dict(list(d.items())[-MOST:]))
    return "PIXXELSPOOL_" + name


def waiting() -> bool:
    """Is there a button somebody may still tap?"""
    now = time.time()
    return any(e["until"] > now and not e.get("done") for e in _load().values())


# ------------------------------------------------------------------ the buttons

def _out(conn) -> dict:
    """The spools taken out of an AMS that have a slot to go back to: {id: {event, slot, since}}."""
    return {r["id"]: dict(r) for r in conn.execute(
        "SELECT s.id, s.slot_id AS slot, s.dryer_until AS dryer, MAX(e.id) AS event, MAX(e.ts) AS since FROM spools s "
        "JOIN events e ON e.spool_id = s.id AND e.action = 'from_ams' WHERE s.needs_return = 1 AND s.ams_slot IS NULL AND s.slot_id IS NOT NULL GROUP BY s.id")}


def for_spool(sid: int, key: str) -> list:
    """Below a message about a spool that came out of the AMS: it is back, all of them are, no reminder for this one."""
    since = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(time.time() - TOGETHER_H * 3600))
    with db.session() as conn:
        out = _out(conn)
    me = out.get(sid)
    if not me:
        return []
    spool = lambda r: [r["id"], r["event"], r["slot"]]
    both = [r for r in out.values() if r["id"] == sid or r["since"] >= since and not r["dryer"]]
    b = [(_offer("back", key, spools=[spool(me)]), BACK)]
    if len(both) > 1:
        b.append((_offer("back", key, spools=[spool(r) for r in both]), ALL, len(both)))
    if key.startswith("removed:") and int(settings.load().get("return_min") or 0):
        b.append((_offer("quiet", key, spool=sid, since=me["since"]), QUIET))
    return b


def settled(key: str) -> bool:
    """A message about a spool out of the AMS that could not go out yet: it is back in the meantime."""
    m = re.match(r"(?:removed|ret):(\d+)(?::|$)", key)
    if not m:
        return False
    with db.session() as conn:
        r = conn.execute("SELECT needs_return, ams_slot FROM spools WHERE id = ?", (int(m[1]),)).fetchone()
    return not r or bool(r["ams_slot"]) or not r["needs_return"]


def for_plate(e: dict, key: str, mark: str) -> list:
    """Below the question before a planned print (planned.py): its build plate is empty."""
    return [(_offer("plate", key, entry=e["id"], at=e["start_at"], mark=mark), PLATE)]


# ------------------------------------------------------------------ a tap

def tapped(name: str) -> None:
    """habuttons.on_tap: a button of a message was tapped."""
    m = NAME.fullmatch(name)
    e = _load().get(m[1]) if m else None
    if not e:
        return log.info("A tap on a button that is not from here")
    phone = hapush.phone_of(m[2] or "")
    with _lock:         # one after the other: two phones, a double tap
        e, now = _load().get(m[1]) or e, time.time()
        if now - e.get("done", 0) < TWICE_S:
            return
        try:
            say = [(OLD, [], e["key"], None)] if now > e["until"] else DO[e["kind"]](e)
        except logic.InventoryError as ex:
            say = [(str(ex), [], e["key"], None)]
        except Exception:       # the database is busy, the disk full …: the message is gone from the phone, it has to know
            log.exception("A tap not carried out")
            say = [(FAILED, [], e["key"], None)]
        else:
            d = _load()
            if m[1] in d:
                d[m[1]]["done"] = now
                jsonfile.save(PATH, d)
    for text, args, key, buttons in say:
        hapush.answer(phone, text, args, key, "/#queue" if e["kind"] == "plate" else "/", buttons)


def _name(sp) -> str:
    color = (sp["name_de"] if settings.lang() == "de" else sp["name_en"]) or sp["color_name"] or ""
    return " ".join(x for x in (sp["line"], color) if x)


def _back(e: dict) -> list:
    done, moved, ams, lies = [], [], [], []
    with db.session(write=True) as conn:
        out = _out(conn)
        for sid, event, slot in e["spools"]:
            r = conn.execute(logic.SPOOL_SELECT + " WHERE s.id = ?", (sid,)).fetchone()
            if not r or r["status"] == "empty":
                continue
            if r["ams_slot"]:
                ams.append(_name(r))
            elif not r["needs_return"]:
                lies.append(_name(r))
            elif sid not in out or out[sid]["event"] != event:      # out once more since: the message about that counts
                continue
            elif r["slot_id"] != slot:
                moved.append((sid, _name(r), r["slot_id"]))
            else:
                actions.put_back(conn, sid)
                done.append([sid, event])
    if done:
        live.broadcast({"type": "changed"})
        # the messages about them go from all phones
        hapush.clear({x["key"] for x in _load().values() if x["kind"] == "back" and len(x["spools"]) == 1 and x["spools"][0][:2] in done})
    # it was put where the message said, PixxelSpool has another slot for it by now: asked again with that one
    say = [(TAKEN, [n, slot], f"removed:{sid}", for_spool(sid, f"removed:{sid}")) for sid, n, slot in moved]
    if done or say:
        return say
    return [("In the AMS again: {0}", [", ".join(ams)], e["key"], None) if ams else
            ("Put back already: {0}", [", ".join(lies)], e["key"], None) if lies else (OLD, [], e["key"], None)]


def _quiet(e: dict) -> list:
    """No "Not put back yet" for this spool this time (watcher._returns)."""
    with db.session() as conn:
        r = conn.execute(logic.SPOOL_SELECT + " WHERE s.id = ?", (e["spool"],)).fetchone()
    if r:
        notices.remember("removed", f"ret:{e['spool']}:{e['since']}", "Not put back yet: {0} belongs on slot {1}", [_name(r), r["slot_id"] or "–"])
    return []


def _plate(e: dict) -> list:
    from . import planned, printqueue
    from .api import queue
    with db.session() as conn:
        row = next((r for r in printqueue.planned(conn) if r["id"] == e["entry"] and r["start_at"] == e["at"]), None)
    if not row or time.time() > e["at"] - EARLY_S:
        return [(OLD, [], e["key"], None)]
    if row["clear"] is None or row["clear"] != e["mark"]:
        if planned.free(row["printer"]) and planned.mark(row["printer"]) != e["mark"]:       # something was printed since
            return [(OLD, [], e["key"], None)]
        queue.queue_change(row["id"], {"clear": True})
    return [("Confirmed. Starts at {1}: {0}", [planned._name(row), push.clock(e["at"])], e["key"], None)]


DO = {"back": _back, "quiet": _quiet, "plate": _plate}
