"""Planned prints: an entry of the print queue that starts by itself at a set time (queue.start_at, printqueue.py).

The user says when they plan it that the build plate is empty. That holds until something prints on this printer: from then
on it has to be said again (queue.clear, the button in the queue). At its time the print only starts when everything is as
it should be; otherwise it stays in the queue without a time and a notice says why (planned_check.py looks at the filament
long before and says so in time). It never starts late: only a printer
that is out of reach for a moment is waited for. And the laser or cutting module (H2 series): while it sits on the toolhead at
that time, the print waits as long as it takes (hold.module). Its mat may lie in the printer then, so afterwards somebody has to
say that the build plate is empty: with that it starts.

It can have its filament dried in the AMS before: every AMS the print takes filament from, so that it is done COOL_S before
the start. It dries at what everything lying in it stands (bambu.dry_plan). A printer busy at that time is waited for, the
drying gets shorter then. Another planned print that takes its filament from the same AMS ends it: it dries again after that, for as long
as there is time. Whatever comes of it, the print starts at its time.
"""
from __future__ import annotations

import logging
import sqlite3
import threading
import time

from . import bambu, db, hms, jobnames, logic, notices, planned_check, printqueue, push, settings, taps

log = logging.getLogger("planned")
TICK_S = 15
ASK_S = 45 * 60         # so long before a planned print a message asks for the build plate that nobody confirmed yet
GAP_S = 4 * 60          # out of sight for longer: something may have been printed that nobody saw
STOP_S = 60             # an AMS that goes on drying is told again to stop
WAIT_S = 10 * 60         # so long a printer that cannot be reached right now is waited for
EARLY_S = 20 * 60        # a drying that ends so long before its time was cut short
COOL_S = 10 * 60         # the drying is over so long before the start
TRY_S = 24 * 3600        # a start older than this is not looked into any more after a restart (also: one from a backup)
_stopped: dict = {}      # entry -> when an AMS still drying was last told to stop
_sent: dict = {}         # printer -> the planned print it was sent last
_seen: dict = {}         # entry -> why it did not start yet, since it is due
_dry_seen: dict = {}     # entry -> why its drying did not begin yet
_in_view: dict = {}      # printer -> when it was last seen printing nothing, see _plates()
_dry_off: dict = {}      # entry -> since when its AMS dries no more although its time is not over
_stop = threading.Event()

NOT_CLEAR = "The build plate was not confirmed as empty after the last print"
MODULE = "Take the module off the toolhead first"
STILL = "The printer is still printing"
NO_MATCH = planned_check.WHY["color"]
MISSED = "PixxelSpool was not running at that time"
DRYING = "The AMS is still drying"
ERROR = "The printer shows an error"
BROKEN = "Something went wrong, the log says more"
_BRIEF = (DRYING, "Printer is not connected", "The printer has not reported its state yet", "A print file is on its way to this printer already", BROKEN)


def busy(pid: str) -> bool:
    from .api import control, printfiles
    from .live import printers
    t = printers.get(pid)
    return bool(t and bambu.job(t.snapshot())["state"] in bambu.BUSY) or control.starting(pid) or pid in printfiles.reprinting


def module(pid: str) -> bool:
    """The laser or cutting module sits on this printer."""
    from .live import printers
    return bambu.module_there(printers.get(pid))


def mark(pid: str) -> str:
    """What the printer printed last: stored with "the build plate is empty", so a print in between shows."""
    from .live import printers
    t = printers.get(pid)
    return bambu.job(t.snapshot())["task"] if t else ""


def window_mark(pid: str) -> str:
    """The same for a start window that stands open: the same file printed again meanwhile shows as well."""
    from .live import printers
    t = printers.get(pid)
    return f"{mark(pid)}#{getattr(t, 'print_no', 0)}" if t else ""


def said_empty(pid: str) -> bool:
    """Nothing was printed on it since the user said, for any planned print, that its build plate is empty."""
    m = mark(pid)
    return bool(m) and (settings.load().get("plate_ok") or {}).get(pid) == m and not _unseen(pid, _in_view.get(pid), time.time())


def said(pid: str, m: str) -> None:
    """The user says so now (m: mark())."""
    _in_view[pid] = time.time()
    settings.store_plate(pid, m)


def _plates(now: float) -> None:
    """Something prints on a printer, or may have while nobody looked (_unseen): what was said about its build plate is over. The
    mark alone does not tell that when the same file is printed again: PixxelSpool sends prints without an id of their own."""
    from .live import printers
    ok = settings.load().get("plate_ok") or {}
    for pid, t in list(printers.items()):
        on = bool(t) and bambu.job(t.snapshot())["state"] in bambu.BUSY or module(pid)
        if not on and not free(pid):        # out of sight, or a print is on its way to it
            continue
        if pid in ok and (on or _unseen(pid, _in_view.get(pid), now)):
            settings.store_plate(pid, "")
        if not on:
            _in_view[pid] = now


def free(pid: str) -> bool:
    """Its build plate can be said to be empty: it is connected and prints nothing."""
    from .live import printers
    return bambu.startable(printers.get(pid)) and not busy(pid)


def _error(t) -> bool:
    """The printer shows an error (not: the last print was cancelled). A start by hand clears it, nobody is there now."""
    n = int(bambu._f(bambu.job(t.snapshot())["print_error"], 0) or 0)
    return bool(n) and f"{n:08X}" not in hms.CANCELLED


def not_now(e: dict) -> str:
    """The last look right before the command goes out, the file is on the printer by then: why not after all."""
    from .live import printers
    t = printers.get(e["printer"])
    return "Printer is not connected" if not t else MODULE if module(e["printer"]) else NOT_CLEAR if mark(e["printer"]) != e["clear"] else ERROR if _error(t) else ""


def _why(e: dict) -> str:
    """Why this entry cannot start right now, "" when it can."""
    from .api import queue
    from .live import printers
    pid, t = e["printer"], printers.get(e["printer"])
    if busy(pid):
        return STILL
    if not t or t.state.get("status") != "connected":
        return "Printer is not connected"
    if not bambu.startable(t):
        return "The printer has not reported its state yet"
    if e["clear"] is None or mark(pid) != e["clear"] or _unseen(pid, e["seen"], time.time()):
        return NOT_CLEAR
    if _error(t):
        return ERROR
    pick, why = queue.pick_slots(e, pid)
    p = planned_check.problems(pid, [e]).get(e["id"])
    if p and p["code"] in planned_check.WHY:
        return planned_check.WHY[p["code"]]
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
        with db.session(write=True) as conn:        # it may have been the one for a later print: that dries again
            for r in printqueue.planned(conn):
                st = r["dry_st"] or {}
                if r["id"] != e["id"] and r["printer"] == e["printer"] and "short" not in st and any(u["ams"] in on and _early(st, u, time.time()) for u in st.get("units") or []):
                    printqueue.set_dry(conn, r, {**st, "short": _minutes(st, time.time()), "again": True})
    return bool(on)


def _minutes(st: dict, now: float) -> int:
    return max(0, int((now - st["at"]) / 60))


def _early(st: dict, u: dict, now: float) -> bool:
    """The time this AMS was to dry is far from over (min: what was left of a drying that ran already)."""
    return now < st["at"] + u.get("min", st["hours"] * 60) * 60 - EARLY_S


def _cut_short(e: dict, now: float) -> bool:
    """The drying for this print ended long before its time (stopped at the printer, a power cut): said and noted. True then."""
    from .live import printers
    st, t = e["dry_st"], printers.get(e["printer"])
    if "units" not in st or "short" in st or now - st["at"] < 120:
        return False
    if not t or t.state.get("status") != "connected" or not t.fresh:
        return False
    on = _drying_now(t)
    if not any(u["ams"] not in on and _early(st, u, now) for u in st["units"]):
        _dry_off.pop(e["id"], None)
        return False
    since = _dry_off.setdefault(e["id"], now)
    if now - since < 60:        # a single report without it
        return False
    _dry_off.pop(e["id"], None)
    with db.session(write=True) as conn:
        kept = printqueue.set_dry(conn, e, {**st, "short": _minutes(st, since)})
    if kept:
        _say_short(e)
    return kept


def _say_short(e: dict) -> None:
    notices.add("dry", f"planneddry:{e['id']}:{int(e['start_at'])}", "The drying before the planned print ended early: {0}", [_name(e)], "warn", "queue:")


def dry_from(e: dict) -> float:
    return e["start_at"] - e["dry_h"] * 3600 - COOL_S


def dry_view(e: dict) -> dict:
    """For the queue: {"from", "hours"}, once it began {"on": it still runs, "min": minutes left}, ended
    early {"short": the minutes it ran}, else {"no": why}."""
    from .live import printers
    st, t = e["dry_st"], printers.get(e["printer"])
    if not st or st.get("again"):
        return {"from": dry_from(e), "hours": e["dry_h"]}
    if "short" in st:
        return {"short": st["short"], "hours": st["hours"]}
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
        mats = []
        for x in inside:
            if (x["name"] == name or x["name"].startswith(name + " ·")) and (x.get("spool") or x.get("occupied") or x.get("type") not in ("", None, "Empty")):
                # the spool booked here and what the printer says: when they differ, the more delicate one counts
                both = {db.material((x.get("spool") or {}).get("line") or ""), "" if x.get("type") == "Empty" else x.get("type") or ""}
                mats += sorted(both - {""}) or [""]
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
        on, got = {u["unit"]: u["drying"]["min"] for u in bambu.dry_units(t.snapshot().get("print") or {}) if u["drying"]}, []
        mine = {u["ams"] for u in (e["dry_st"] or {}).get("units") or [] if u.get("own")}       # begun for it before (again)
        for u in units or []:
            try:
                r = {"ok": True} if u["ams"] in on else t.control("dry", {**{k: u[k] for k in ("ams", "temp", "filament")}, "hours": hours})
            except Exception as ex:
                r = {"ok": False, "why": str(ex)}
            if r.get("ok"):
                got.append({**u, "own": u["ams"] not in on or u["ams"] in mine, **({"min": on[u["ams"]]} if u["ams"] in on else {})})      # own: begun for this print
            else:
                no = r.get("why") or str(bambu.BambuThread.refusal(r))
        why = "" if got else no
        st = {"at": now, "hours": hours, "units": got}
        log.info("Drying before planned print %s: %s", e["id"], why or ", ".join(f"{u['name']} {u['temp']} °C {hours} h" for u in got))
    _dry_seen.pop(e["id"], None)
    _dry_off.pop(e["id"], None)
    ran = {k: v for k, v in (e["dry_st"] or {}).items() if k != "again"} if why else {}       # not again: what it had dried before counts
    ran = ran if ran.get("short", 0) >= 30 else {}
    with db.session(write=True) as conn:
        kept = printqueue.set_dry(conn, e, ran or ({"no": why} if why else st))
    if not kept:        # removed or changed while the command was on its way
        dropped({**e, "dry_st": None if why else st})
    elif ran:
        _say_short(e)
    elif why:
        notices.add("dry", f"planneddry:{e['id']}:{int(e['start_at'])}", "No drying before the planned print: {0}. {1}", [_name(e), why], "warn", "queue:")
    return True


def dropped(e: dict | None, printed: bool = False) -> None:
    """This planned entry was removed or changed (e: as it was), or a copy of it was started by hand on its printer (printed).
    A drying begun only for it ends, too, once nothing dries for it any more."""
    from .live import printers
    st = (e or {}).get("dry_st") or {}
    mine = [u for u in st.get("units") or [] if u.get("own")]
    t = printers.get(e["printer"]) if mine else None
    if not t:
        return
    with db.session() as conn:
        rows = printqueue.planned(conn)
    if not printed and any(r["id"] == e["id"] and r["printer"] == e["printer"] and r["dry_h"] for r in rows):       # only its time changed
        return
    others = {u["ams"] for r in rows if r["printer"] == e["printer"] and "short" not in (r["dry_st"] or {}) for u in (r["dry_st"] or {}).get("units") or []}
    mine = [u for u in mine if u["ams"] not in others]

    def run():
        on = {u["unit"]: u["drying"] for u in bambu.dry_units(t.snapshot().get("print") or {})}
        for u in mine:
            if _same_drying(on.get(u["ams"]), u, st):
                try:
                    t.control("dry_stop", {"ams": u["ams"]})
                    log.info("Drying of %s stopped, the planned print %s is gone", u["name"], e["id"])
                except Exception as ex:
                    log.info("Drying not stopped: %s", ex)
    threading.Thread(target=run, daemon=True, name="planned-dry-stop").start()       # the printer may take seconds to answer


def _same_drying(d: dict | None, u: dict, st: dict) -> bool:
    """The drying running in an AMS (bambu.dry_units) is the one begun for a planned print: as hot, and as much of it left."""
    gone = time.time() - st["at"]
    if not d:
        return gone < 120       # begun just now, the printer has not reported it yet
    return (d["temp"] is None or abs(d["temp"] - u["temp"]) < 1) and d["filament"] in ("", u["filament"]) \
        and abs(d["min"] - (st["hours"] * 60 - gone / 60)) <= 20


def _name(e: dict) -> str:
    from . import archive
    n = (archive.meta(e["sha"]) or {}).get("name") or ""
    return jobnames.shown(n.rsplit(".gcode.3mf", 1)[0].rsplit(".3mf", 1)[0]) or n or "Print job"


def _not_started(e: dict, why: str, key: str = "") -> None:
    log.info("Planned print %s not started: %s", e["id"], why)
    notices.add("print", f"planned:{e['id']}:{int(e['start_at'])}{key}", "Planned print not started: {0}. {1}", [_name(e), why], "warn", "queue:", printer=e["printer"])


def _start(e: dict) -> None:
    from .api import queue
    try:
        queue.start_entry(e, e["printer"], plan=True)
    except logic.InventoryError as ex:
        _sent.pop(e["printer"], None)
        if e.get("off"):        # whoever did it knows
            log.info("Planned print %s not started: its time was taken away", e["id"])
        else:
            _not_started(e, str(ex))
        _settled(e["printer"])
    except Exception:
        _sent.pop(e["printer"], None)
        log.exception("planned print")
        _not_started(e, "The printer refused the command")
        _settled(e["printer"])
    else:
        notices.add("print", f"planned:{e['id']}:{int(e['start_at'])}", "Planned print started: {0}", [_name(e)], "info", "queue:", push_too=False)
    _tell()


def withdrawn(qid: int, payload: dict) -> None:
    """A change of this entry (queue_change) while its file is on its way to the printer: its time is used up by then, so nothing
    else says that it was taken away or moved, or that it is to print elsewhere. It must not start then (e["off"], send_print)."""
    for e in list(_sent.values()):
        if e["id"] == qid and ("start_at" in payload or "printer" in payload and (payload["printer"] or None) != e["printer"]):
            e["off"] = True


def sending(pid: str, e: dict | None, jb: dict, row: dict | None) -> bool:
    """The start command goes out now (e: the planned print, None: started by hand, jb: the printer's job before it, row: the
    queue entry as it was): kept for resume(). False: could not be kept, which holds up nobody who starts a print by hand."""
    try:
        with db.session(write=True) as conn:
            printqueue.set_try(conn, pid, {"e": e, "sent": {"state": jb["state"], "task": jb["task"], "row": row, "at": time.time()}})
    except sqlite3.OperationalError as ex:
        if e:
            raise
        log.warning("Start on %s not noted: %s", pid, ex)
        return False
    return True


def _settled(pid: str) -> None:
    with db.session(write=True) as conn:
        printqueue.set_try(conn, pid, None)


def answered(pid: str, began: bool | None) -> None:
    """What the printer did after the start command (api/control.starting). Nothing: the notice said it had started. None: it
    was out of sight and does not say."""
    e = _sent.pop(pid, None)
    if e and not began:
        if began is None:
            notices.add("print", f"planned:{e['id']}:{int(e['start_at'])}:lost", "Connection lost when the planned print started: {0}. Please check the printer.",
                        [_name(e)], "warn", "queue:", printer=pid)
        else:
            _not_started(e, "The printer did not begin to print", ":none")
    try:
        _settled(pid)
    except sqlite3.OperationalError as ex:
        if e:
            raise
        log.warning("Start on %s not settled: %s", pid, ex)      # only looked at after a restart


def resume() -> None:
    """After a restart: a print that was on its way to its printer just then. A planned one not sent yet: it did not start, the
    usual notice says so. Sent (also by hand, e is None then): the printer tells what came of it once it is connected
    (api/control.starting), and until then nothing else starts on it."""
    from .api import control
    with db.session() as conn:
        tries, ids = printqueue.tries(conn), {r["id"] for r in printqueue.rows(conn)}
    for pid, d in tries.items():
        e, sent = d["e"], d.get("sent")
        if time.time() - (e["start_at"] if e else sent["at"]) > TRY_S or not sent:
            if not sent and e["id"] in ids and time.time() - e["start_at"] <= TRY_S:
                _not_started(e, MISSED)
            _settled(pid)
        elif pid not in control.start_pending:
            if e:
                _sent[pid] = e
            if sent["row"]:
                control.sent_entry[pid] = sent["row"]
            control.start_pending[pid] = {"at": time.time(), "state": sent["state"], "task": sent["task"], "lost": True}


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
    b = busy(pid) or module(pid)       # with the module on, its mat may lie on it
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
        try:
            control.starting(pid)
        except Exception:
            log.exception("planned prints: %s", pid)
    try:
        _plates(time.time())
    except Exception:
        log.exception("planned prints, build plates")
    with db.session() as conn:
        rows = printqueue.planned(conn)
    now, told, begun, unseen = time.time(), False, set(), set()
    due = {e["printer"] for e in rows if now >= e["start_at"]}
    for pid in {e["printer"] for e in rows if e["clear"] is not None}:
        try:
            told |= _look(pid, [e for e in rows if e["printer"] == pid], now)
        except Exception:
            log.exception("planned prints: %s", pid)
            unseen.add(pid)         # not known whether its build plate is still empty: nothing starts on it this time
    for e in rows:
        if e["printer"] in begun:       # one start at a time: the next look says that it prints
            continue
        try:
            told |= _due(e, now, begun, e["printer"] in unseen, e["printer"] in due)
        except Exception:       # only this one: the others keep their time
            log.exception("planned print %s", e["id"])
            _seen[e["id"]] = BROKEN
    try:
        told |= planned_check.look(rows, now)
    except Exception:
        log.exception("planned prints, ahead")
    for e in rows:
        try:
            told |= _ask(e, now)
        except Exception:
            log.exception("planned print %s", e["id"])
    if told:
        _tell()


def _ask_from(start: float) -> float:
    """When to ask for the build plate of a print that starts then: at night the evening before."""
    return planned_check.by_day(start - ASK_S)


def _ask(e: dict, now: float) -> bool:
    """Its time is near and nobody said that the build plate is empty since the last print: asked once, also on the phone
    and the watch. The camera picture shows what lies on it."""
    if e["clear"] is not None or not _ask_from(e["start_at"]) <= now < e["start_at"] - taps.EARLY_S or not free(e["printer"]):
        return False
    if module(e["printer"]):
        return notices.add("print", f"planask:{e['id']}:{int(e['start_at'])}:module", "Planned for {1}: {0}. Take the module off the toolhead first.",
                           [_name(e), push.clock(e["start_at"])], "warn", "queue:", push_too=not planned_check.night(now), printer=e["printer"])
    m = mark(e["printer"])
    key = f"planask:{e['id']}:{int(e['start_at'])}:{m}"
    return notices.add("print", key, "Planned for {1}: {0}. Is the build plate empty?", [_name(e), push.clock(e["start_at"])], "info", "queue:",
                       push_too=not planned_check.night(now), printer=e["printer"], buttons=lambda: taps.for_plate(e, key, m))


def waits(e: dict) -> bool:
    """Its time came while the module was on the toolhead: it waits."""
    return bool((e.get("hold") or {}).get("module"))


def _wait(e: dict, now: float) -> bool | None:
    """The module sits on the printer, or sat there when the time of this entry came: told, and waited for. None: nothing to wait for."""
    key = f"planned:{e['id']}:{int(e['start_at'])}:"
    if module(e["printer"]):
        if waits(e):
            return False
        with db.session(write=True) as conn:
            printqueue.set_hold(conn, e, {**(e.get("hold") or {}), "module": True})
        notices.add("print", key + "module", "Planned print waits: {0}. Take the module off the toolhead first.", [_name(e)], "warn", "queue:",
                    push_too=not planned_check.night(now), printer=e["printer"])
        return True
    if not waits(e):
        return None
    why = _why(e)
    if why == NOT_CLEAR and free(e["printer"]):
        return notices.add("print", f"{key}plate:{mark(e['printer'])}", "Planned print waits: {0}. Is the build plate empty? It starts as soon as you confirm.",
                           [_name(e)], "info", "queue:", push_too=not planned_check.night(now), printer=e["printer"])
    return False if why == NOT_CLEAR or why == STILL or why in _BRIEF else None


def _due(e: dict, now: float, begun: set, unseen: bool, other: bool) -> bool:
    """One planned entry: dried or started when its time has come. other: the time of one on this printer has come, nothing
    begins to dry before that is settled. True when the pages have to know."""
    if now < e["start_at"]:
        if not e["dry_h"]:
            return False
        if not e["dry_st"] or e["dry_st"].get("again"):
            return not other and now >= dry_from(e) and _dry(e, now)
        return _cut_short(e, now)
    held = None if unseen else _wait(e, now)
    if held is not None:
        return held
    late = now > e["start_at"] + WAIT_S and not waits(e)
    why = _seen.get(e["id"]) or MISSED if late else BROKEN if unseen else _why(e)
    if why in _BRIEF and not late:
        _seen[e["id"]] = why
        return False
    with db.session(write=True) as conn:        # its time is used up, whatever comes of it: never a second start
        mine = printqueue.unplan(conn, e["id"], e["start_at"], why in planned_check.WHY.values())
        if mine and not why:
            printqueue.set_try(conn, e["printer"], {"e": e})
            _sent[e["printer"]] = e
    _seen.pop(e["id"], None)
    _dry_off.pop(e["id"], None)
    if not mine:        # changed or removed just now
        return False
    if why:
        _not_started(e, why)
        return True
    begun.add(e["printer"])
    try:
        threading.Thread(target=_start, args=(e,), daemon=True, name="planned-print").start()
    except RuntimeError:        # no thread to be had
        _sent.pop(e["printer"], None)
        _not_started(e, BROKEN)
        _settled(e["printer"])
    return False


def _run() -> None:
    try:
        resume()
    except Exception:
        log.exception("planned prints")
    while not _stop.wait(TICK_S):
        try:
            tick()
        except Exception:
            log.exception("planned prints")


def start() -> None:
    threading.Thread(target=_run, daemon=True, name="planned").start()
