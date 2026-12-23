"""Planned prints: an entry of the print queue that starts by itself at a set time (queue.start_at, printqueue.py).

The user says when they plan it that the build plate is empty. That holds until something prints on this printer: from then
on it has to be said again (queue.clear, the button in the queue). At its time the print only starts when everything is as
it should be; otherwise it stays in the queue without a time and a notice says why. It never starts late: only a printer
that is out of reach for a moment is waited for.

It can have its filament dried in the AMS before: every AMS the print takes filament from, so that it is done COOL_S before
the start. It dries at what everything lying in it stands (bambu.dry_plan). A printer busy at that time is waited for, the
drying gets shorter then. Whatever comes of it, the print starts at its time.
"""
from __future__ import annotations

import logging
import threading
import time

from . import bambu, db, jobnames, logic, notices, printqueue

log = logging.getLogger("planned")
TICK_S = 15
GAP_S = 4 * 60          # out of sight for longer: something may have been printed that nobody saw
STOP_S = 60             # an AMS that goes on drying is told again to stop
WAIT_S = 10 * 60         # so long a printer that cannot be reached right now is waited for
COOL_S = 10 * 60         # the drying is over so long before the start
_stopped: dict = {}      # entry -> when an AMS still drying was last told to stop
_sent: dict = {}         # printer -> the planned print it was sent last
_seen: dict = {}         # entry -> why it did not start yet, since it is due
_dry_seen: dict = {}     # entry -> why its drying did not begin yet
_stop = threading.Event()

NOT_CLEAR = "The build plate was not confirmed as empty after the last print"
NO_MATCH = "The loaded filament does not match the print file"
MISSED = "PixxelSpool was not running at that time"
DRYING = "The AMS is still drying"
_BRIEF = (DRYING, "Printer is not connected", "The printer has not reported its state yet", "A print file is on its way to this printer already")


def busy(pid: str) -> bool:
    from .api import control, printfiles
    from .live import printers
    t = printers.get(pid)
    return bool(t and bambu.job(t.snapshot())["state"] in printqueue.BUSY) or control.starting(pid) or pid in printfiles.reprinting


def mark(pid: str) -> str:
    """What the printer printed last: stored with "the build plate is empty", so a print in between shows."""
    from .live import printers
    t = printers.get(pid)
    return bambu.job(t.snapshot())["task"] if t else ""


def free(pid: str) -> bool:
    """Its build plate can be said to be empty: it is connected and prints nothing."""
    from .live import printers
    return bambu.startable(printers.get(pid)) and not busy(pid)


def _why(e: dict) -> str:
    """Why this entry cannot start right now, "" when it can."""
    from .api import queue
    from .live import printers
    pid, t = e["printer"], printers.get(e["printer"])
    if busy(pid):
        return "The printer is still printing"
    if not t or t.state.get("status") != "connected":
        return "Printer is not connected"
    if not bambu.startable(t):
        return "The printer has not reported its state yet"
    if e["clear"] is None or mark(pid) != e["clear"] or _unseen(pid, e["seen"], time.time()):
        return NOT_CLEAR
    pick, why = queue.pick_slots(e, pid)
    if not why and _still_drying(e, t, _units(pick)):
        return DRYING
    return NO_MATCH if why in queue.HOLD else why


def _drying_now(t) -> set:
    return {u["unit"] for u in bambu.dry_units(t.snapshot().get("print") or {}) if u["drying"]}


def _units(pick: dict) -> set:
    """The AMS units these slots are in ({filament id: gid})."""
    return {g if g >= bambu.HT_BASE else g // 4 for g in map(int, pick.values()) if g < 254}


def _still_drying(e: dict, t, units: set) -> bool:
    """An AMS this print takes filament from still dries at its start: stopped, and waited for."""
    on = units & _drying_now(t)
    if on and time.time() - _stopped.get(e["id"], 0) >= STOP_S:
        _stopped[e["id"]] = time.time()
        for uid in on:
            try:
                t.control("dry_stop", {"ams": uid})
            except Exception as ex:
                log.info("Drying not stopped: %s", ex)
    return bool(on)


def dry_from(e: dict) -> float:
    return e["start_at"] - e["dry_h"] * 3600 - COOL_S


def dry_view(e: dict) -> dict:
    """For the queue: {"from", "hours"}, once it began {"on": it still runs, "min": minutes left}, else {"no": why}."""
    from .live import printers
    st, t = e["dry_st"], printers.get(e["printer"])
    if not st:
        return {"from": dry_from(e), "hours": e["dry_h"]}
    if "no" in st:
        return {"no": st["no"]}
    ids = {u["ams"] for u in st["units"]}
    left = [u["drying"]["min"] for u in (bambu.dry_units(t.snapshot().get("print") or {}) if t else []) if u["drying"] and u["unit"] in ids]
    return {"on": bool(left) or time.time() < st["at"] + 120, "min": max(left, default=st["hours"] * 60), "hours": st["hours"]}


def dry_units(e: dict, pid: str) -> tuple:
    """How the AMS units this entry prints from would dry on this printer: ([bambu.dry_plan], why not). A unit that cannot
    dry is left out; no unit at all on this printer can: None instead of the list."""
    from .api import ams, queue
    from .live import printers
    t = printers.get(pid)
    if not t:
        return [], "Printer is not connected"
    p = t.snapshot().get("print") or {}
    if not any(bambu.dry_plan(p, u["unit"], []) for u in bambu.dry_units(p)):
        return None, "This AMS cannot dry"
    pick, why = queue.pick_slots(e, pid)
    if pick is None:
        return [], NO_MATCH if why in queue.HOLD else why
    out, inside = [], ams.view(pid)
    for uid in sorted(_units(pick)):
        name = bambu.unit_name(uid)
        mats = [db.material((x.get("spool") or {}).get("line") or "") or ("" if x.get("type") == "Empty" else x.get("type") or "")
                for x in inside if (x["name"] == name or x["name"].startswith(name + " ·")) and (x.get("spool") or x.get("occupied") or x.get("type") not in ("", None, "Empty"))]
        d = bambu.dry_plan(p, uid, mats)
        if d:
            out.append(d)
    return out, "" if out else "This AMS cannot dry"


def _dry(e: dict, now: float) -> bool:
    """The time to dry before this print has come. True when it is settled."""
    from .api import signin
    from .live import printers
    pid, t, st, why = e["printer"], printers.get(e["printer"]), None, ""
    hours = min(e["dry_h"], int((e["start_at"] - COOL_S - now + 120) // 3600))
    if hours < 1:
        why = _dry_seen.pop(e["id"], None) or "There was no time left"
    elif not t or t.state.get("status") != "connected":
        _dry_seen[e["id"]] = "Printer is not connected"
        return False
    elif busy(pid) or not bambu.startable(t):
        _dry_seen[e["id"]] = "The printer is still printing"
        return False
    elif not signin.adv_allowed() or bambu.signed(t.snapshot().get("print") or {}):
        why = "The printer allows this only in LAN-only mode with developer mode"
    else:
        units, no = dry_units(e, pid)
        if units == []:         # the filament for it can still be put in
            _dry_seen[e["id"]] = no
            return False
        on, got = _drying_now(t), []
        for u in units or []:
            try:
                r = {"ok": True} if u["ams"] in on else t.control("dry", {**{k: u[k] for k in ("ams", "temp", "filament")}, "hours": hours})
            except Exception as ex:
                r = {"ok": False, "why": str(ex)}
            if r.get("ok"):
                got.append(u)
            else:
                no = r.get("why") or str(bambu.BambuThread.refusal(r))
        why = "" if got else no
        st = {"at": now, "hours": hours, "units": got}
        log.info("Drying before planned print %s: %s", e["id"], why or ", ".join(f"{u['name']} {u['temp']} °C {hours} h" for u in got))
    _dry_seen.pop(e["id"], None)
    with db.session(write=True) as conn:
        printqueue.set_dry(conn, e, {"no": why} if why else st)
    if why:
        notices.add("dry", f"planneddry:{e['id']}:{int(e['start_at'])}", "No drying before the planned print: {0}. {1}", [_name(e), why], "warn", "queue:")
    return True


def _name(e: dict) -> str:
    from . import archive
    n = (archive.meta(e["sha"]) or {}).get("name") or ""
    return jobnames.shown(n.rsplit(".gcode.3mf", 1)[0].rsplit(".3mf", 1)[0]) or n or "Print job"


def _not_started(e: dict, why: str, key: str = "") -> None:
    log.info("Planned print %s not started: %s", e["id"], why)
    notices.add("print", f"planned:{e['id']}:{int(e['start_at'])}{key}", "Planned print not started: {0}. {1}", [_name(e), why], "warn", "queue:", printer=e["printer"])


def _start(e: dict) -> None:
    from .api import queue
    _sent[e["printer"]] = e
    try:
        queue.start_entry(e, e["printer"])
    except logic.InventoryError as ex:
        _sent.pop(e["printer"], None)
        _not_started(e, str(ex))
    except Exception:
        _sent.pop(e["printer"], None)
        log.exception("planned print")
        _not_started(e, "The printer refused the command")
    else:
        notices.add("print", f"planned:{e['id']}:{int(e['start_at'])}", "Planned print started: {0}", [_name(e)], "info", "queue:", push_too=False)
    _tell()


def answered(pid: str, began: bool) -> None:
    """What the printer did after the start command (api/control.starting). Nothing: the notice said it had started."""
    e = _sent.pop(pid, None)
    if e and not began and time.time() - e["start_at"] < 3600:
        _not_started(e, "The printer did not begin to print", ":none")


def _tell() -> None:
    from .live import broadcast
    broadcast({"type": "queue"})
    broadcast({"type": "notices", **notices.unread()})


def _unseen(pid: str, seen, now: float) -> bool:
    """Something may have been printed that nobody saw: without an id of its own the last print looks the same after another
    one of this file, and after the printer was off."""
    m = mark(pid)
    return (not m or m.startswith("local:")) and now - (seen or 0) > GAP_S


def _look(pid: str, rows: list, now: float) -> bool:
    """Is the build plate still as it was said? True when it has to be said again."""
    b = busy(pid)
    if not b and not free(pid):     # out of sight
        return False
    seen = min((e["seen"] or 0 for e in rows if e["clear"] is not None), default=now)
    lost = b or _unseen(pid, seen, now)
    if not lost and now - seen < 60:
        return False
    with db.session(write=True) as conn:
        printqueue.unclear(conn, pid) if lost else printqueue.watched(conn, pid, now)
    if lost:
        for e in rows:
            e["clear"] = None
    return lost


def tick() -> None:
    from .api import control
    for pid in list(control.start_pending):     # what became of the last start command, also when no page asks
        control.starting(pid)
    with db.session() as conn:
        rows = printqueue.planned(conn)
    now, told, begun = time.time(), False, set()
    for pid in {e["printer"] for e in rows if e["clear"] is not None}:
        told |= _look(pid, [e for e in rows if e["printer"] == pid], now)
    for e in rows:
        if e["printer"] in begun:       # one start at a time: the next look says that it prints
            continue
        if now < e["start_at"]:
            if e["dry_h"] and not e["dry_st"] and now >= dry_from(e):
                told |= _dry(e, now)
            continue
        late = now > e["start_at"] + WAIT_S
        why = _seen.get(e["id"]) or MISSED if late else _why(e)
        if why in _BRIEF and not late:
            _seen[e["id"]] = why
            continue
        _seen.pop(e["id"], None)
        with db.session(write=True) as conn:        # its time is used up, whatever comes of it: never a second start
            mine = printqueue.unplan(conn, e["id"], e["start_at"])
        if not mine:        # changed or removed just now
            continue
        if why:
            _not_started(e, why)
            _tell()
        else:
            begun.add(e["printer"])
            threading.Thread(target=_start, args=(e,), daemon=True, name="planned-print").start()
    if told:
        _tell()


def _run() -> None:
    while not _stop.wait(TICK_S):
        try:
            tick()
        except Exception:
            log.exception("planned prints")


def start() -> None:
    threading.Thread(target=_run, daemon=True, name="planned").start()
