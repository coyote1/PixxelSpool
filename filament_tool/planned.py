"""Planned prints: an entry of the print queue that starts by itself at a set time (queue.start_at, printqueue.py).

The user says when they plan it that the build plate is empty. That holds until something prints on this printer: from then
on it has to be said again (queue.clear, the button in the queue). At its time the print only starts when everything is as
it should be; otherwise it stays in the queue without a time and a notice says why. It never starts late: only a printer
that is out of reach for a moment is waited for.
"""
from __future__ import annotations

import logging
import threading
import time

from . import bambu, db, jobnames, logic, notices, printqueue

log = logging.getLogger("planned")
TICK_S = 15
WAIT_S = 10 * 60         # so long a printer that cannot be reached right now is waited for
_seen: dict = {}         # entry -> why it did not start yet, since it is due
_stop = threading.Event()

NOT_CLEAR = "The build plate was not confirmed as empty after the last print"
NO_MATCH = "The loaded filament does not match the print file"
MISSED = "PixxelSpool was not running at that time"
_BRIEF = ("Printer is not connected", "The printer has not reported its state yet", "A print file is on its way to this printer already")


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
    if e["clear"] is None or mark(pid) not in ("", e["clear"]):
        return NOT_CLEAR
    why = queue.pick_slots(e, pid)[1]
    return NO_MATCH if why in queue.HOLD else why


def _name(e: dict) -> str:
    from . import archive
    n = (archive.meta(e["sha"]) or {}).get("name") or ""
    return jobnames.shown(n.rsplit(".gcode.3mf", 1)[0].rsplit(".3mf", 1)[0]) or n or "Print job"


def _not_started(e: dict, why: str) -> None:
    log.info("Planned print %s not started: %s", e["id"], why)
    notices.add("print", f"planned:{e['id']}:{int(e['start_at'])}", "Planned print not started: {0}. {1}", [_name(e), why], "warn", "queue:", printer=e["printer"])


def _start(e: dict) -> None:
    from .api import queue
    try:
        queue.start_entry(e, e["printer"])
    except logic.InventoryError as ex:
        _not_started(e, str(ex))
    except Exception:
        log.exception("planned print")
        _not_started(e, "The printer refused the command")
    else:
        notices.add("print", f"planned:{e['id']}:{int(e['start_at'])}", "Planned print started: {0}", [_name(e)], "info", "queue:", push_too=False)
    _tell()


def _tell() -> None:
    from .live import broadcast
    broadcast({"type": "queue"})
    broadcast({"type": "notices", **notices.unread()})


def tick() -> None:
    with db.session() as conn:
        rows = printqueue.planned(conn)
    now, told = time.time(), False
    for e in rows:
        if e["clear"] is not None and busy(e["printer"]):       # something prints: the plate is not empty afterwards
            e["clear"] = None
            with db.session(write=True) as conn:
                printqueue.unclear(conn, e["printer"])
            told = True
        if now < e["start_at"]:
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
