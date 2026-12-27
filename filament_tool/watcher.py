"""The watcher: follows the running prints, books them when they are over (stats.py), and looks regularly at what else is
worth a notification (notices.py): messages of the printers, stock, humidity, orders, updates …
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
import threading
import time
from datetime import date, datetime, timedelta
from typing import Callable, Optional

from . import amsdry, bambu, bedcool, db, drying, homeassistant, insights, logic, notices, push, settings, shoplist, spareparts, taps

log = logging.getLogger(__name__)

KEEP_DAYS = 90
CHECK_EVERY = 30        # seconds
BACK_S = 60      # a hidden printer message gone this long shows up again when it comes back (right after the start it is missing for a moment)
HAND_S = 15 * 60         # steps of loading a spool by hand this close belong together: one note
HAND_GONE_S = 60         # ... and it goes when the printer has not asked for this long
AWAY_S = 12 * 3600      # a printer message gone this long may be told again
UNSEEN_MIN = 10         # an end nobody saw longer ago than this: the print is booked at that time, not now
UNSEEN_H = 24           # a print that ended while PixxelSpool was off is booked when it is back within this time
HALT_S = 30             # a print that stops again so soon after it was told: not told twice
TOGETHER = 90           # seconds: an error message and a pause this close belong together
LATE_WAITS = (30, 120, 600)     # seconds before each attempt to read a print file after the print
MORNING = 8             # what went wrong at night is reported from this hour on
EVENING = 22            # no shopping hints after this hour
MIN_EVERY = 600         # seconds between two looks at the minimum stock
ROOM_MINUTES = 10       # the room air has to be bad for this long
INVOICE_AFTER = 7       # days after an order without its shop invoice: remind to add it
INVOICE_UNTIL = 45      # older orders are not reminded of any more (also those from before this notice existed)
BUSY, ENDS = bambu.BUSY, ("finish", "failed")


def _unnamed() -> str:
    """What a print without a name is called."""
    return {"de": "Druck", "es": "Impresión", "fr": "Impression"}.get(settings.lang(), "Print")


def _stamp() -> str:
    return datetime.now().isoformat(timespec="seconds")


def ams_hum_limit(trays: list) -> int:
    """Highest good humidity for what is loaded in one AMS (the page has the same rule: amsHumLimit)."""
    lim = 50
    for t in trays:
        m = f"{t.get('type') or ''} {t.get('sub') or ''}".upper()
        lim = min(lim, 20 if re.search(r"\b(PA|PAHT|PC|TPU|PVA|PPA)(?![A-Z])", m) else 30 if re.search(r"\b(PETG|PCTG|PET|ABS|ASA|HIPS)(?![A-Z])", m) else 50)
    return lim


def _spool_name(sp: dict) -> str:
    return " ".join(x for x in (sp.get("line"), settings.color_name(sp) or sp.get("name_en") or sp.get("name_de")) if x)


def _exists(key: str) -> bool:
    with db.session() as conn:
        return conn.execute("SELECT 1 FROM notices WHERE key = ?", (key,)).fetchone() is not None


def _morning_day() -> str:
    """The day for what is told once a day: it begins in the morning, so no phone rings at midnight."""
    return (datetime.now() - timedelta(hours=MORNING)).date().isoformat()


class Watcher(threading.Thread):
    """Background thread: checks printer, stock and cabinet climate periodically and creates notifications."""

    def __init__(self, get_printers: Callable, get_pname: Callable, get_ha: Callable, get_job: Callable,
                 on_new: Callable[[], None], on_stock: Callable[[], None] = lambda: None):
        """get_printers() -> {id: BambuThread}; get_pname(id) -> printer name or "" with a single printer;
        get_job(id) -> filament check of that printer's job."""
        super().__init__(daemon=True, name="notices")
        self.get_printers, self.get_pname, self.get_ha, self.get_job, self.on_new = get_printers, get_pname, get_ha, get_job, on_new
        self.on_stock = on_stock        # something about a spool changed: the pages load the stock again
        self._msgs: dict = {}        # printer -> codes of the messages it shows right now
        self._gone_h: dict = {}      # printer -> code of a hidden message that went -> since when
        self._away: dict = {}        # printer -> code of a message that went -> since when
        self._stood: dict = {}       # printer -> codes it showed at the first look after a start, as long as they stay
        self._bad_at: dict = {}      # printer -> (when, code) of the error message that last came into the bell
        self._paused: dict = {}      # printer -> (when, key) of the last "Print paused"
        self._halted: dict = {}      # printer -> (when, key) of the last message that its print stands still, see _halt()
        self._hand: dict = {}        # printer -> [key of the notice, its text, when it last asked, still in the bell, pushed], see _by_hand()
        self._job_state: dict = {}
        self._before: dict = {}      # printer -> its state at the look before, see check()
        self._job_start: dict = {}
        self._used_kwh: dict = {}    # printer -> electricity of the print that just ended, see _meter()
        self._dry = amsdry.Watch(lambda key: ((ha.state.get("energy") if (ha := self.get_ha()) else None) or {}).get(key), homeassistant.read_energy)
        self._booked: dict = {}      # printer -> (key, record, run) of the print booked last, see _record()
        self._skipped: dict = {}     # printer -> objects skipped in the running print (the most it reported)
        self._lock = threading.RLock()
        self._runs: dict = {}        # printer -> the print it reports: {"task", "at": [[when, progress]], "over", "cut"}, see look()
        self._run: dict = {}         # printer -> the one of _runs this thread follows
        self._last: dict = {}        # printer -> what the running print needs, as last seen (see _missed)
        self._seen: dict = {}        # printer -> when it last reported anything
        self._since = time.strftime("%Y-%m-%d %H:%M:%S")
        self._seats: dict = {}       # printer -> AMS slot -> the spools in it during the running print, see _seat()
        self._tags: dict = {}        # printer -> AMS slot -> the Bambu tag in it during the running print, "" if it changed
        self._task: dict = {}        # printer -> the job _seats belongs to
        self._saved: dict = {}       # printer -> (job, _seats, progress) as last stored, see _save_seats()
        self._outs: dict = {}        # printer -> codes "spool ran out" it shows right now, see _ran_out()
        self._gone: dict = {}        # (printer, code) -> the spool that ran out last with it
        self._wake = threading.Event()
        self._last_daily = None
        self.restored = False       # a backup was restored since the last look, see anew()
        self._fine: set = set()      # see _lasting()
        self._room_since: Optional[float] = None
        self._min_at = 0.0
        self._bed = bedcool.Beds(self._next_job)

    def wake(self) -> None:
        self._wake.set()

    def forget(self, pid: str) -> None:
        """A printer was removed: added again it gets the same id and must not go on with the print or the messages of before."""
        with self._lock:
            for d in (self._msgs, self._away, self._gone_h, self._stood, self._bad_at, self._paused, self._halted, self._hand, self._job_state, self._before, self._job_start, self._used_kwh, self._booked, self._skipped, self._runs, self._run,
                      self._last, self._seen, self._seats, self._tags, self._task, self._saved, self._outs):
                d.pop(pid, None)
        with db.session() as conn:
            conn.execute("DELETE FROM seats WHERE printer = ?", (pid,))
            conn.execute("DELETE FROM energy WHERE printer = ?", (pid,))
            self._dry.forget(conn, pid)
            self._bed.forget(conn, pid)
            conn.execute("UPDATE printer_msgs SET printer = '' WHERE printer = ?", (pid,))
            conn.execute("DELETE FROM printer_msgs_hidden WHERE printer = ?", (pid,))

    def gone(self, ids: Optional[list] = None) -> None:
        """Spools were deleted (None: all): a new one gets the same id and must not be charged with the running print."""
        from .actions import forget_seats
        with self._lock:
            for seats in list(self._seats.values()):
                forget_seats(seats, ids)
            for k in [k for k, i in list(self._gone.items()) if ids is None or i in ids]:
                self._gone.pop(k, None)

    def anew(self) -> None:
        """A backup was restored: the spools and prints known here belong to the state before. What follows is like the first
        look after a start."""
        with self._lock:
            for d in (self._msgs, self._away, self._gone_h, self._stood, self._bad_at, self._paused, self._halted, self._hand, self._job_state, self._before, self._job_start, self._used_kwh, self._booked, self._skipped, self._runs, self._run,
                      self._last, self._seen, self._seats, self._tags, self._task, self._saved, self._outs, self._gone, self._fine):
                d.clear()
            self._since = time.strftime("%Y-%m-%d %H:%M:%S")
            self._dry.anew()
            self._bed.anew()

    def look(self, pid: str, b) -> bool:
        """Every report of the printer: note when the print reached which progress. A weight holds all that was printed
        before it, so a print only takes off what came after (_due). Returns True when a print began or ended or lost an object."""
        if not b or b.state.get("status") != "connected" or not getattr(b, "fresh", True):
            return False
        snap = b.snapshot()
        j = bambu.job(snap)
        st, task, now = j["state"], j["task"] or j["name"], time.strftime("%Y-%m-%d %H:%M:%S")
        if not st or not task:
            return False
        p = 100 if st == "finish" else j["progress"] or 0
        with self._lock:
            seen, self._seen[pid] = self._seen.get(pid, self._since), now
            run = self._runs.get(pid)
            begun = st in BUSY and (run is None or bool(run["over"])) or run is not None and run["task"] != task and st in BUSY + ENDS
            if not begun and st in BUSY and run["at"] and pid in self._last:
                begun = bambu.runs_again(task, run["at"][-1][1], p, time.monotonic() - self._last[pid]["at"])
            if begun:
                _, at, cut = self._load_seats(pid, task, p) if run is None else ({}, [], {})
                # already under way: it began after the last report, a weight from between the two holds what was printed
                run = self._runs[pid] = {"task": task, "at": at or ([[seen, p]] if p else []), "over": "", "cut": cut}
            if run is None or run["over"] or st not in BUSY + ENDS:
                return begun
            gone, had = (snap.get("print") or {}).get("s_obj"), run["cut"]
            if st in ("running", "pause") and isinstance(gone, list):       # not while it prepares: perhaps still those of the print before
                run["cut"] = {str(x): had.get(str(x), max(1, int(j["layer"] or 0))) for x in gone}
            at, old = list(run["at"]), bambu._f((snap.get("print") or {}).get("mc_percent"), 0)
            if st in ("prepare", "slicing"):
                run["old"] = old        # perhaps still that of the print before: when it fails now, nothing was printed
            elif st != "failed":
                run.pop("old", None)
            elif run.get("old") == p:
                p = 0
            if at and (st == "failed" or at[-1][1] - 5 <= p):        # a step back (H2C: 100, 99, 100): what was printed stays printed
                p = max(p, at[-1][1])
            while at and at[-1][1] > p:
                at.pop()
            if len(at) > 1 and at[-1][1] == at[-2][1] == p:     # still there (a pause): from when to when
                at.pop()
            if st in ENDS:
                run["ended"] = self._until(at, now, p)
            # the preparation counts as percent, too (see _laid()): how far it was when the first layer began
            pre = self._prepared(at)
            if st == "running" and j["layers"] and j["layer"] is not None and p < 100:
                if j["layer"] < 1:
                    pre = max(pre, p)
                elif j["layer"] <= 1 and at and (at[-1][1] <= 2 or at[-1][1] == pre) and p - at[-1][1] >= 20 \
                        and datetime.fromisoformat(now) - datetime.fromisoformat(at[-1][0]) <= timedelta(seconds=60):
                    pre = p         # the jump and the first layer came in one report
            at.append([now, p, j["remaining_min"] if st == "running" else None, *([pre] if pre else [])])
            if begun or len(at) == 1:
                at[0] = [self._start_of_its_own(pid, task, at[0][0]), *at[0][1:]]
            run["at"] = at
            if st in ENDS:
                run["over"] = st
            return begun or st in ENDS or run["cut"] != had

    def _start_of_its_own(self, pid: str, task: str, t: str) -> str:
        """A print without an id is told apart by its start (_printer): two printers that begin the same file in one second, or
        are first seen printing it, must not share it, or only one of the two prints would be booked."""
        taken = {r["at"][0][0] for q, r in self._runs.items() if q != pid and r["task"] == task and r["at"]}
        while t in taken:
            t = (datetime.fromisoformat(t) + timedelta(seconds=1)).strftime("%Y-%m-%d %H:%M:%S")
        return t

    @staticmethod
    def _until(at: list, now: str, p: float) -> str:
        """The print is over, its end was perhaps not seen (the printer was out of reach): it did not go on until now, but as
        long as the last report said. Noted in at (see look()), so a weight from after that holds the whole print.
        Returns this moment, "" if it ended just now."""
        t, was, left = (*at[-1], None)[:3] if at else (now, p, None)
        if p <= was or not isinstance(left, (int, float)) or not left and was < 99:       # 0 min at its start: not known yet
            return ""
        end = (datetime.fromisoformat(t) + timedelta(minutes=left * (p - was) / (100 - was))).strftime("%Y-%m-%d %H:%M:%S")
        if end < now:
            at.append([end, p])
            if datetime.fromisoformat(now) - datetime.fromisoformat(end) > timedelta(minutes=UNSEEN_MIN):
                return end
        return ""

    @staticmethod
    def _prepared(at: list) -> float:
        return max((x[3] for x in at if len(x) > 3), default=0)

    @staticmethod
    def _laid(at: list, p: float) -> float:
        """How much of the filament is printed at p percent. The percentage is one of time and counts heating, leveling and so on:
        a short print is at 60 % when its first layer begins, and nothing was printed until then (noted in at, see look())."""
        pre = Watcher._prepared(at)
        return max(0.0, (p - pre) * 100 / (100 - pre)) if 0 < pre < 100 else p

    def laid(self, pid: str, task: str, p: float) -> float:
        """The same for the running print."""
        run = self._runs.get(pid)
        return self._laid(run["at"], p) if run and run["task"] == task else p

    @staticmethod
    def _due(conn, spool_id: int, at: list, start: float, stop: float) -> float:
        """The share of this stretch of the print that still has to come off the spool: not what was printed before it was
        weighed. at: see look()."""
        r = conn.execute("SELECT measured_at FROM spools WHERE id = ?", (spool_id,)).fetchone()
        when = r["measured_at"] if r else None
        n = sum(1 for x in at if when and x[0] <= when)
        if not n:
            return 1.0
        done = at[n - 1][1]
        if n < len(at):         # between two reports: in proportion
            a, b, t = (datetime.fromisoformat(x) for x in (at[n - 1][0], at[n][0], when))
            done += (at[n][1] - done) * ((t - a) / (b - a))
        return 1.0 if done <= start else 0.0 if done >= stop else (stop - done) / (stop - start)

    def taken(self, pid: str, task: str, rows: list, progress: float) -> dict:
        """What the running print has taken from each spool and is not in its rest yet: {spool id: grams}.
        rows: [{slot, spool_id, grams}] with the amounts of the whole print."""
        run, saved = self._runs.get(pid), self._saved.get(pid)
        seats = json.loads(saved[1]) if saved and saved[0] == task else {}
        out: dict = {}
        for r in self._shares([{**r, "grams": r["grams"] * self.laid(pid, task, progress) / 100} for r in rows], progress, seats, run["at"] if run and run["task"] == task else []):
            if r["spool_id"]:
                out[r["spool_id"]] = out.get(r["spool_id"], 0) + r["grams"] * r.get("due", 1)
        return out

    def cut(self, pid: str) -> dict:
        """The objects skipped in the running print: {number: the layer it was at, they do not grow from there on}."""
        return dict((self._runs.get(pid) or {}).get("cut") or {})

    def run(self) -> None:
        try:
            if self._no_file():
                self.on_new()
        except Exception as e:
            log.warning("Notifications: %s", e)
        while True:
            self._wake.clear()
            try:
                if self.check():
                    self.on_new()
            except Exception as e:  # never let the thread die
                log.warning("Notifications: %s", e)
            self._wake.wait(CHECK_EVERY)

    def check(self) -> bool:
        """Run all checks once. Returns True if any new notification was created."""
        new = False
        if self.restored:       # a look that ran meanwhile may have noted something again
            self.restored = False
            self.anew()
        for pid, b in self.get_printers().items():
            try:
                self._before.pop(pid, None)
                new |= self._printer(pid, b)
                self._before.pop(pid, None)
                new |= self._job(pid)
            except Exception as e:      # the other printers are still looked at
                log.warning("Notifications: %s", e)
                if isinstance(e, sqlite3.OperationalError) and self._before.get(pid):      # e.g. locked: the next look does it again
                    self._job_state[pid] = self._before[pid]
        self._beds()
        new |= self._climate()
        new |= self._returns()
        new |= self._ams_humidity()
        new |= self._reader_battery()
        new |= self._room()
        new |= self._min_stock()
        new |= self._invoice()
        new |= self._budget()
        new |= self._parts()
        new |= self._dryer()
        new |= self._rollback()
        new |= self._nightly()
        new |= self._offsite()
        new |= self._setup()
        new |= self._firmware()
        from . import installs, updater
        installs.look()
        today = _morning_day()
        failed = updater.auto_failed()
        if failed:      # the bell said it is being installed
            new |= notices.add("update", f"secupdate:{failed}", "Security update available: PixxelSpool {0}. Please install it soon.",
                               [failed], "warn", "opt:updatetool")
        if self._last_daily == today and not new:
            new = updater.again() and self._update()
        else:
            new |= self._stock()
            new |= self._update()
            self._last_daily = today
            with db.session() as conn:
                conn.execute("DELETE FROM notices WHERE ts < datetime('now', 'localtime', ?)", (f"-{KEEP_DAYS} days",))
        return new

    def _beds(self) -> None:
        """The bed of a finished print cools down: the second push, see bedcool.py."""
        for pid, b in self.get_printers().items():
            on = b and b.state.get("status") == "connected" and getattr(b, "fresh", True)
            snap = b.snapshot() if on else None
            self._bed.look(pid, snap and (snap.get("print") or {}), bool(on) and bambu.job(snap)["state"] in BUSY)

    # --- printer: print finished / failed, error messages
    def _printer(self, pid: str, b) -> bool:
        if not b or b.state.get("status") != "connected" or not getattr(b, "fresh", True):
            return False        # not fresh: what is known is from before the connection was lost
        j = bambu.job(b.snapshot())
        module = j["at_module"]
        j["two_d"] = j["two_d"] or j["calibration"]        # a calibration is no print either
        if not j["state"]:      # connected, its first report is still to come
            return False
        self.look(pid, b)
        if j["state"] == "failed" and (self._runs.get(pid) or {}).get("old") == j["progress"]:
            j["progress"] = 0       # see look()
        from . import jobnames
        st, task, raw = j["state"], j["task"] or j["name"], j["name"]
        name = jobnames.of_job(j) or _unnamed()     # #192: readable, or the name the user gave it
        pn = self.get_pname(pid)
        # with several printers the texts name the printer: "Print finished on {1}: {0}"
        on = (lambda tpl: tpl.replace(": {0}", " on {1}: {0}")) if pn else (lambda tpl: tpl)
        args = [name, pn] if pn else [name]
        new = False
        prev, self._job_state[pid] = self._job_state.get(pid), st
        gap = 0.0
        if prev is None and st in ENDS and not j.get("two_d") and (gap := self._ended_unseen(pid, task, st, j.get("progress") or 0)):
            prev = "running"
        self._before[pid] = prev
        if prev is None and not gap:
            new |= self._lost(pid, st, task, raw, j.get("progress") or 0, pn)
        from . import hms
        snap, sn = b.snapshot().get("print") or {}, getattr(b, "_serial", "")
        msgs = hms.decode(snap.get("hms"), snap.get("print_error"), sn, settings.lang())
        for m in msgs:
            if m["ecode"] not in self._msgs.get(pid, ()):
                notices.saw_message(m, hms._dev(sn), pid, first=pid not in self._msgs)
        fresh = {m["ecode"] for m in msgs} - self._msgs[pid] if pid in self._msgs else set()
        now, first = {m["ecode"] for m in msgs}, pid not in self._msgs
        # what was told is kept under the print the printer names, also long after its end, or without one under the printer
        told_as = [f"hms:{pid}::"] + ([f"hms:{task}{'@' + self._job_start.get(pid, '') if task.startswith('local:') else ''}:"] if task else [])
        if not first:
            gone = self._msgs[pid]
        else:                   # after a restart: what was told before and may have gone meanwhile
            with db.session() as conn:
                gone = {c for start in told_as for r in conn.execute("SELECT key FROM notices WHERE substr(key, 1, ?) = ?", (len(start), start)).fetchall()
                        if re.fullmatch(r"[0-9A-F]{8,16}", c := r[0][len(start):])}
        # a message without a print is told once while it stands; gone for AWAY_S it may come again (not one that is only
        # missing for a moment, e.g. right after the printer was switched on)
        away = self._away.setdefault(pid, {})
        for c in gone - now:
            away.setdefault(c, time.time())
        # during a print it is told once, however long that takes
        if over := [c for c, since in away.items() if st not in BUSY and time.time() - since > AWAY_S]:
            with db.session() as conn:
                conn.executemany("UPDATE notices SET key = key || '#' || id WHERE key = ?", [(start + c,) for c in over for start in told_as])
        for c in {*over, *now}:
            away.pop(c, None)
        self._msgs[pid] = now
        self._stood[pid] = now if first else self._stood.get(pid, set()) & now
        hid = notices.hidden(pid)       # hidden until the printer takes it back: gone for a minute, it counts as a new one again
        gone_h = self._gone_h.setdefault(pid, {})
        for c in hid - now:
            if time.time() - gone_h.setdefault(c, time.time()) > BACK_S:
                notices.set_hidden(pid, c, False)
                gone_h.pop(c, None)
        for c in now & gone_h.keys():
            del gone_h[c]
        off = notices.silent(pid) if msgs else set()
        loud = [m for m in msgs if m["ecode"] not in off and (not module or hms.alarm(m["ecode"], hms._dev(sn)))]
        at = time.monotonic()
        # an error that stopped the print: one notification says both, not "paused" and the error on its own
        stopped = next((m for m in loud if m["ecode"] in fresh and m["level"] == "bad" and m["text"]), None) if st == "pause" and (
            prev == "running" or at - self._paused.get(pid, (-TOGETHER, ""))[0] < TOGETHER) else None
        when, code = self._bad_at.get(pid, (-TOGETHER, ""))
        told = at - when < TOGETHER and any(m["ecode"] == code for m in loud)      # the error came a moment before the pause and still stands
        run, was = self._runs.get(pid), self._run.get(pid)
        other = prev in BUSY and st in BUSY + ENDS and was is not None and run is not was
        if other:               # the print before ended between two looks
            new |= self._missed(pid, was, pn)
            prev = "idle" if st in BUSY else "prepare"
        if st in BUSY and prev not in BUSY or other:
            # from the stored log of the print: the same time after a restart, so its messages are not told twice
            self._job_start[pid] = next((x[0] for x in (run or {}).get("at") or []), "") or time.strftime("%Y-%m-%d %H:%M:%S")
            if prev is not None:        # not after a restart in the middle of a print
                from . import stats
                with db.session() as conn:
                    stats.missed_prints(conn, b.state.get("trays"))
            self._seats[pid] = self._load_seats(pid, task, j.get("progress") or 0)[0] if prev is None else {}
            self._task[pid], self._run[pid], self._tags[pid] = task, run, {}
            self._skipped.pop(pid, None)
        if st in ("running", "pause", *ENDS) and j.get("skipped"):      # not while it prepares: perhaps still those of the print before
            self._skipped[pid] = max(self._skipped.get(pid, 0), j["skipped"])
        if st in BUSY and task:         # not yet said which print it is: what is known of the one before stays
            v = self.get_job(pid) or {}
            self._last[pid] = {"raw": raw, "at": time.monotonic(), "pct": j.get("progress") or 0, "two_d": j.get("two_d"), "min": getattr(b, "total_min", None),
                               "jv": {**v, "rows": [{**r, "need_g": (r.get("need_g") or 0) + (r.get("used_g") or 0)} for r in v.get("rows") or []]}}
        if st in BUSY or st in ENDS and prev in BUSY:
            far = 100 if st == "finish" else max(j.get("progress") or 0, self._reached(pid) if st == "failed" else 0)
            self._seat(pid, far)
            tags = self._tags.setdefault(pid, {})
            for t in b.state.get("trays") or []:
                tag = t.get("tray_uuid") or ""
                tags[t["name"]] = tag if tags.get(t["name"], tag) == tag else ""
            if st != "finish":
                self._ran_out(pid, hms.ran_out(snap.get("hms")), far, b.state.get("trays") or [], pn)
            if st in BUSY:      # over: they go together with the booking (_record), so one that is cut short is made up for after the start
                self._save_seats(pid, True)
        with db.session() as conn:      # before the print is added up: a drying at the same meter takes its share off
            self._dry.look(conn, pid, bambu.name_of(pid), snap, st in BUSY)
        new |= self._dried()
        self._meter(pid, task, st, None if gap > TOGETHER * 10 else prev, j)      # after a long gap the meter counted more than the print
        if task.startswith("local:"):
            # #189: a print started on the printer has no id of its own: its start tells two prints of one file apart
            # (statistics, and the notices "finished", "failed", "file not readable" of each print)
            task += "@" + self._job_start.get(pid, "")
        if prev is not None and prev != st and not j.get("two_d"):    # laser and cutting jobs are not prints
            # only a print PixxelSpool saw running is booked: after a restart (e.g. an update) the printer still
            # reports the last finished job, which must not be booked a second time
            if st in ENDS:
                far = max(j.get("progress") or 0, self._reached(pid) if prev in BUSY else 0) if st == "failed" else 100      # not seen running: what is known is of the print before
                new |= self._closed(pid, task, name, st, far, raw, pn, prev in BUSY)
            elif st == "pause" and prev == "running" and (loud or not any(m["ecode"] not in hms.CANCELLED for m in msgs)) and not stopped and not told:      # not when only a message switched off stopped it (door open)
                self._paused[pid] = (at, self._halt(pid, f"pause:{task}:{int(j['progress'] or 0)}", at))
                h = self._hand.get(pid)
                asked = h and h[4] and at - h[2] < HAND_S       # the push said already what the print waits for
                new |= notices.add("print", self._paused[pid][1], on("Print paused: {0}"), args, "warn", push_too=not asked, printer=pid)
            elif st not in BUSY and prev in BUSY:       # cancelled, and the printer only says "idle"
                last, was = self._last.get(pid) or {}, self._run.get(pid)
                far = last.get("pct", 0)
                gap = far >= 1 and time.monotonic() - last["at"] > TOGETHER       # out of reach until now: perhaps it was finished
                self._tried(pid, gap or (self._laid(was["at"], far) if was else far) >= 1)
                if gap:
                    new |= self._end_unknown(self._task[pid], self._job_start.get(pid, ""), last["raw"], pn, self._used_by(pid))
                self._save_seats(pid, False)
            # a separate check: it must not swallow the "failed" notice above
            if st in ENDS and prev in BUSY:
                new |= self._queue_note(pid, task, pn)
        elif prev is None and st == "pause" and (not msgs or self._told_at_a_stop_before(pid, task, loud, int(j["progress"] or 0))) and not j.get("two_d") and self._ran_before(pid) and not notices.known(f"hms:{task}@{int(j['progress'] or 0)}:%"):
            # it stopped while PixxelSpool was off (the power was gone: both start again, and the print waits); told before: the key says so
            new |= notices.add("print", f"pause:{task}:{int(j['progress'] or 0)}", on("Print paused: {0}"), args, "warn", printer=pid)
        if st in ENDS and prev in BUSY:
            self._save_seats(pid, False)
        # a spool ran out: a tap opens it, to check it out
        link = lambda m: f"spool:{self._gone[pid, m['ecode']]}" if (pid, m["ecode"]) in self._gone and m["ecode"] in self._outs.get(pid, ()) else "url:" + m["url"]
        if stopped:     # can happen more than once in a print (a second spool runs out): the progress is in the key
            m, key = stopped, f"hms:{task}:{stopped['ecode']}"
            notices.hide_key(self._paused.pop(pid, (0, ""))[1])
            new |= notices.add("printer" if "printer" in push.kinds() else "print", self._halt(pid, f"hms:{task}@{int(j['progress'] or 0)}:{m['ecode']}", at),
                       "Print paused on {2}: {3}. {1} ({0})" if pn else "Print paused: {2}. {1} ({0})",
                       [m["code"], m["text"], pn, name] if pn else [m["code"], m["text"], name], "bad", link(m), printer=pid)
            notices.remember("printer", key, "")
        # restarted after the end of a print without an id: its start is not known any more; the messages that stood there
        # all along were told
        lost = task.endswith("@")
        new |= self._by_hand(pid, next((m for m in loud if hms.by_hand(m["ecode"])), None), st, pn, first)
        for m in loud:   # every message once per print
            if hms.by_hand(m["ecode"]):
                continue
            if hms.passing(m["ecode"]) or lost and m["ecode"] in self._stood[pid] and notices.known(f"hms:{task}%:{m['ecode']}"):
                continue
            if m["text"]:
                tpl, a = ("Printer error {0} ({2}): {1}", [m["code"], m["text"], pn]) if pn else ("Printer error {0}: {1}", [m["code"], m["text"]])
                if m["level"] != "bad":
                    tpl, a = ("Printer message {0} ({2}): {1}", [*a]) if pn else ("Printer message {0}: {1}", [*a])
            else:
                tpl, a = ("Printer error {0} ({1}). Please check the printer.", [m["code"], pn]) if pn \
                    else ("Printer error {0}. Please check the printer.", [m["code"]])
            if notices.add("printer", f"hms:{task or pid + ':'}:{m['ecode']}", tpl, a, m["level"], link(m), printer=pid):
                new = True
                if m["level"] == "bad":
                    self._bad_at[pid] = (at, m["ecode"])
        return new

    def _halt(self, pid: str, key: str, at: float) -> str:
        """The key of a message that the print stands still. A long print is at the same percent for minutes: when it stops there
        once more (tried again, and the filament is stuck again), that is told again, unless the one before came just now."""
        when, told = self._halted.get(pid, (-HALT_S, ""))
        if key != told or at - when >= HALT_S:
            with db.session() as conn:
                conn.execute("UPDATE notices SET key = key || '#' || id WHERE key = ?", (key,))
            self._halted[pid] = (at, key)       # after it: if that fails (locked), the next look does it again
        return key

    def _ran_before(self, pid: str) -> bool:
        """Is this print one PixxelSpool followed before it was started now?"""
        return any(x[0] < self._since for x in (self._runs.get(pid) or {}).get("at") or [])

    def _told_at_a_stop_before(self, pid: str, task: str, msgs: list, p: int) -> bool:
        """What the printer shows was told when this print was not yet at this percent (the power is gone for the second time): it
        is not told once more, but the print stands still again."""
        since = next((x[0] for x in (self._runs.get(pid) or {}).get("at") or [] if int(x[1]) == p), "")
        with db.session() as conn:
            told = [conn.execute("SELECT ts FROM notices WHERE key = ?", (f"hms:{task}:{m['ecode']}",)).fetchone() for m in msgs]
        return bool(told) and all(r and r["ts"] < since for r in told)

    def _reached(self, pid: str) -> float:
        """How far the print got: some report 0 % once they have stopped."""
        at = (self._run.get(pid) or {}).get("at") or []
        return at[-1][1] if at else 0

    def _ended_unseen(self, pid: str, task: str, st: str, progress: float) -> float:
        """At the first look after a restart: seconds since this print, now over, was last seen running, 0 if it was not (or
        is booked: its seats are gone then). It is taken up again as if it had just ended."""
        end = 100 if st == "finish" else progress
        seats, at, _ = self._load_seats(pid, task, 100)
        try:
            gap = max(1.0, (datetime.now() - datetime.fromisoformat(at[-1][0])).total_seconds()) if at else 0
        except (ValueError, TypeError):
            return 0
        if not gap or gap > UNSEEN_H * 3600:
            return 0
        ended = self._until(at, time.strftime("%Y-%m-%d %H:%M:%S"), max(end, at[-1][1]))
        with self._lock:
            run = self._runs[pid] = {"task": task, "at": [*at, [time.strftime("%Y-%m-%d %H:%M:%S"), max(end, at[-1][1])]], "over": st, "ended": ended}
        self._seats[pid], self._task[pid], self._run[pid], self._job_start[pid] = seats, task, run, at[0][0]
        return gap

    def _by_hand(self, pid: str, m: Optional[dict], st: str, pn: str, first: bool) -> bool:
        """The external spool is loaded by hand and the printer asks for each step: one note in the bell with the step it
        waits for now, gone when it is done. A push only while a print waits for it, and not on top of "Print paused"."""
        now, h = time.monotonic(), self._hand.get(pid)
        if first:       # after a restart: the note from before
            with db.session() as conn:
                r = conn.execute("SELECT key FROM notices WHERE key LIKE ? AND hidden = 0 ORDER BY id DESC LIMIT 1", (f"hand:{pid}:%",)).fetchone()
            h = self._hand[pid] = [r["key"], "", now, True, False] if r else None
        if not m:
            if h and h[3] and now - h[2] > HAND_GONE_S:
                notices.hide_key(h[0])
                h[3] = False
                return True
            return False
        tpl, a = ("Filament by hand ({1}): {0}", [m["text"] or m["code"], pn]) if pn else ("Filament by hand: {0}", [m["text"] or m["code"]])
        if not h or now - h[2] > HAND_S:
            push_it = st in BUSY and now - self._paused.get(pid, (now - HAND_S, ""))[0] >= HAND_S
            h = self._hand[pid] = [f"hand:{pid}:{time.time():.0f}", a[0], now, True, push_it]
            return notices.add("printer", h[0], tpl, a, "info", "url:" + m["url"], push_too=push_it, printer=pid)
        h[2] = now
        if h[1] == a[0]:
            return False
        h[1] = a[0]
        with db.session() as conn:
            conn.execute("UPDATE notices SET title = ?, args = ?, link = ? WHERE key = ? AND hidden = 0", (tpl, json.dumps(a, ensure_ascii=False), "url:" + m["url"], h[0]))
        return True

    def _tried(self, pid: str, printed: bool) -> None:
        """The print started last is over: one from the queue that never began waits there again."""
        try:
            from .api import control
            control.queue_tried(pid, printed)
        except sqlite3.OperationalError:       # this look comes again, see check()
            raise
        except Exception:
            log.exception("Print queue: copy not given back")

    def _closed(self, pid: str, task: str, name: str, st: str, progress: float, raw: str, pn: str, seen: bool, last: Optional[dict] = None) -> bool:
        """A print is over: book it, if it was seen running, and say so. last: see _missed."""
        rec, skipped = None, self._skipped.get(pid, 0)
        run = (last or {}).get("run") or (self._runs.get(pid) if seen else None)
        began = (self._laid(run["at"], progress) if run else progress) >= 1      # not while it still prepared, that counts as percent, too
        self._tried(pid, st == "finish" or began)
        if seen:
            rec = self._record(pid, task, name, st, progress, raw, last, self._used_kwh.get(pid), skipped)
            self._used_kwh.pop(pid, None)
        self._skipped.pop(pid, None)
        link = f"print:{rec['id']}:{rec['month']}" if rec else ""
        cam = "" if last else pid       # the camera picture in the push: not when the next print runs already
        if st == "finish":
            b = None if last else self.get_printers().get(pid)
            bed = (b.snapshot().get("print") or {}).get("bed_temper") if b else None
            new = self._finished(task, name, pn, rec, skipped, link, cam, bedcool.eta_text(pid, bed) if b else [])
            if new and b:
                self._bed.ended(pid, name, pn, task, bed)
            return new
        if rec and began:
            # something was printed: the leftovers can be weighed and entered (a tap opens the print's amounts)
            g = round(rec["grams"] or 0)
            tpl = ("Print on {1} not finished: {0}. Weigh the leftovers and enter them?" if pn else "Print not finished: {0}. Weigh the leftovers and enter them?") \
                + (" Estimated: {2} g" if g else "")
            return notices.add("print", f"failed:{task}", tpl, [name, pn or "", g], "bad", link, printer=cam)
        return notices.add("print", f"failed:{task}", "Print failed on {1}: {0}" if pn else "Print failed: {0}", [name, pn] if pn else [name], "bad", printer=cam)

    @staticmethod
    def _finished(task: str, name: str, pn: str, rec: Optional[dict], skipped: int, link: str, cam: str, more: list) -> bool:
        if rec and skipped:
            # objects were skipped: the amounts of the file are too high, the print can be weighed or corrected
            tpl = ("Print on {1} finished, {2} object skipped: {0}. Check the amounts?" if skipped == 1 else "Print on {1} finished, {2} objects skipped: {0}. Check the amounts?") if pn \
                else ("Print finished, {2} object skipped: {0}. Check the amounts?" if skipped == 1 else "Print finished, {2} objects skipped: {0}. Check the amounts?")
            return notices.add("print", f"skip:{task}", tpl, [name, pn or "", skipped], "warn", link, printer=cam, more=more)
        return notices.add("print", f"finish:{task}", "Print finished on {1}: {0}" if pn else "Print finished: {0}", [name, pn] if pn else [name], "ok", printer=cam, more=more)

    def _missed(self, pid: str, run: dict, pn: str) -> bool:
        """The next print runs already, the end of the one before (run) fell between two looks: book it with what was last
        seen of it. After a longer gap without the printer it is only told: how it ended is not known then."""
        last, end = self._last.get(pid), run["at"][-1][1] if run["at"] else 0
        if not last or last["two_d"] or end < 1:
            return False
        from . import energy, jobnames
        far = (self._runs[pid]["at"] or [[0, 0]])[-1][1] >= end
        if not run["over"] and time.monotonic() - last["at"] > TOGETHER:
            same = far and jobnames.shown(last["raw"]) == jobnames.shown(self._raw(pid)) \
                and not bambu._other_print((run["task"], ""), (self._runs[pid]["task"], ""))      # the same print, only its id is new
            return False if same else self._end_unknown(run["task"], self._job_start.get(pid, ""), last["raw"], pn, self._used_by(pid))
        if not run["over"] and far:
            return False
        if pid not in self._used_kwh:       # else this look is repeated, see _meter()
            with db.session() as conn:
                self._used_kwh[pid] = energy.finish(conn, pid, run["task"])
        task = run["task"] + ("@" + self._job_start.get(pid, "") if run["task"].startswith("local:") else "")
        return self._closed(pid, task, jobnames.shown(last["raw"]) or _unnamed(), run["over"] or "failed", end, last["raw"], pn, True, {**last, "run": run})

    def _raw(self, pid: str) -> str:
        b = self.get_printers().get(pid)
        return bambu.job(b.snapshot())["name"] if b else ""

    def _used_by(self, pid: str) -> set:
        """The spools in the slots the running print needs, as last seen."""
        need = {r["slot"] for r in self._last[pid]["jv"]["rows"] if r.get("need_g")}
        return {segs[-1]["spool_id"] for slot, segs in (self._seats.get(pid) or {}).items() if segs and slot in need} - {None}      # None: deleted since

    @staticmethod
    def _end_unknown(task: str, start: str, raw: str, pn: str, ids: set = frozenset()) -> bool:
        """Nobody saw how this print ended (the printer was out of reach, or PixxelSpool was off), so it is not booked: said
        once in the bell. A tap opens its spool, the storage if there were several."""
        from . import jobnames
        tpl = "PixxelSpool did not see how {0} on {1} ended, so it is not booked. Please check what is left on your spools." if pn \
            else "PixxelSpool did not see how {0} ended, so it is not booked. Please check what is left on your spools."
        name = jobnames.shown(raw) or _unnamed()
        return notices.add("print", f"unseen:{task}" + ("@" + start if task.startswith("local:") else ""), tpl, [name, pn] if pn else [name], "warn",
                           f"spool:{next(iter(ids))}" if len(ids) == 1 else "view:storage", push_too=False)

    def _lost(self, pid: str, st: str, task: str, raw: str, progress: float, pn: str) -> bool:
        """At the first look after a restart: the print that ran before is not there any more and did not end just now
        (see _ended_unseen)."""
        with db.session() as conn:
            r = conn.execute("SELECT task, name, log FROM seats WHERE printer = ?", (pid,)).fetchone()
        try:
            at = json.loads(r["log"] or "[]") if r else []
        except ValueError:
            at = []
        # the same print goes on. Without an id of its own only when it is not less far than before: else the same file runs again
        same = r and (r["task"] == task and (not task.startswith("local:") or at and progress + 1 >= at[-1][1]) or r["name"] == raw and at and progress >= at[-1][1]
                      and not bambu._other_print((r["task"], raw), (task, raw)))
        if not at or not r["name"] or at[-1][1] < 1 or st in BUSY and same:
            return False
        new = self._end_unknown(r["task"], at[0][0], r["name"], pn)
        self._save_seats(pid, False)
        return new

    def _meter(self, pid: str, task: str, st: str, prev: Optional[str], j: dict) -> None:
        """The electricity of the print: the meter of the printer's plug is read at the start, while it runs and at the end."""
        busy = BUSY
        if st not in busy and not (st in ("finish", "failed") and prev in busy):
            return
        from . import energy
        ent = (settings.load().get("meters") or {}).get(pid)
        if not ent or not task or j.get("two_d"):
            return
        edge = st not in busy or prev is not None and prev not in busy
        v = homeassistant.read_energy(ent) if edge else None
        if v is None:
            ha = self.get_ha()
            v = ((ha.state.get("energy") if ha else None) or {}).get(pid)
        with db.session() as conn:
            if prev is not None and prev not in busy and st in busy:      # a new print, also of the same file
                conn.execute("DELETE FROM energy WHERE printer = ?", (pid,))
            energy.count(conn, pid, task, ent, v, st in busy and (j.get("progress") or 0) <= energy.START_PCT)
            if st in busy:
                self._used_kwh.pop(pid, None)
            elif pid not in self._used_kwh:     # else the print could not be booked at the last look (database locked): added up then
                self._used_kwh[pid] = energy.finish(conn, pid, task)

    def _next_job(self, pid: str) -> str:
        """The name of what is next in the print queue for this printer, "" if there is nothing."""
        try:
            from .api import queue
            nxt = queue.queue_next(pid)
        except Exception:
            return ""
        from . import jobnames
        return nxt and (jobnames.shown(nxt[0].rsplit(".gcode.3mf", 1)[0].rsplit(".3mf", 1)[0]) or nxt[0]) + nxt[1] or ""

    def _queue_note(self, pid: str, task: str, pn: str) -> bool:
        """The printer is free and the print queue has something for it: say what, to start it once the plate is
        cleared (never started by itself: something is still on the build plate). The push says it later if one comes
        when the bed has cooled down."""
        name = self._next_job(pid)
        if not name:
            return False
        tpl = "Next in the queue on {1}: {0}. Clear the build plate, then start it." if pn else "Next in the queue: {0}. Clear the build plate, then start it."
        return notices.add("print", f"queue:{task}", tpl, [name, pn] if pn else [name], "info", "queue:", push_too=not self._bed.waits(pid))

    def _seat(self, pid: str, progress: float) -> None:
        """Remember which spool sits in which AMS slot while printing: a spool changed during the print only used its share."""
        now = time.strftime("%Y-%m-%d %H:%M:%S")
        with db.session() as conn:
            here = {r["ams_slot"]: r for r in conn.execute("SELECT id, ams_slot, ams_bound FROM spools WHERE ams_slot IS NOT NULL "
                                                           "AND (printer_id = ? OR printer_id IS NULL)", (pid,))}
        seats = self._seats.setdefault(pid, {})
        for slot, segs in seats.items():
            if (slot not in here or here[slot]["id"] != segs[-1]["spool_id"]) and not segs[-1].get("until"):
                segs[-1]["until"] = now
        for slot, r in here.items():
            segs = seats.setdefault(slot, [])
            if not segs or segs[-1]["spool_id"] != r["id"]:
                segs.append({"spool_id": r["id"], "from": progress if segs else 0, "at": now})
            if segs[-1].pop("until", None):
                segs[-1]["at"] = now          # the same spool is back (also one that "ran out": the filament had only broken)
                segs[-1].pop("out", None); segs[-1].pop("to", None)
            if r["ams_bound"]:
                segs[-1]["bound"] = True

    def _load_seats(self, pid: str, task: str, progress: float) -> tuple:
        """After a restart in the middle of a print: (its seats, its "at" and "cut" of look()) as last stored."""
        try:
            with db.session() as conn:
                r = conn.execute("SELECT data, log, cut FROM seats WHERE printer = ? AND task = ?", (pid, task)).fetchone()
            data, at, cut = (json.loads(r["data"]), json.loads(r["log"] or "[]"), json.loads(r["cut"] or "{}")) if r else ({}, [], {})
        except ValueError:
            return {}, [], {}
        if not isinstance(data, dict) or at and at[-1][1] > progress + 1:      # further than now: an earlier print of the same file
            return {}, [], {}
        return data, at, cut

    def _save_seats(self, pid: str, busy: bool) -> None:
        if not busy:            # over: another print of the same file must not find them
            self._saved.pop(pid, None)
            with db.session() as conn:
                conn.execute("DELETE FROM seats WHERE printer = ?", (pid,))
            return
        at = (self._run.get(pid) or {}).get("at") or []
        if len(at) > 1 and at[-1][1] == at[-2][1]:      # nothing new since the last time: not stored again and again
            at = at[:-1]
        last = self._last.get(pid) or {}
        b = self.get_printers().get(pid)
        now = (self._task.get(pid) or "", json.dumps(self._seats.get(pid) or {}), json.dumps(at), "" if last.get("two_d") else last.get("raw") or "", json.dumps(self.cut(pid)),
               json.dumps(bambu._mapping(b.snapshot().get("print") or {}) if b else []), *(b.sent_now() if b else (0, "")))
        if self._saved.get(pid) != now:
            self._saved[pid] = now
            with db.session() as conn:
                conn.execute("INSERT OR REPLACE INTO seats (printer, task, data, log, name, cut, slots, plate, file) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", (pid, *now))

    def _ran_out(self, pid: str, outs: dict, progress: float, trays: list, pn: str) -> None:
        """The printer says that a spool ran out: it is empty for sure. Remembered at the spool (it is offered for checking
        out, and what was printed from it counts for stats.learn) and for this print: the rest comes from the next spool
        in the slot or, with the filament backup of the AMS, from the slot it switched to."""
        from .logic import log as event
        old, self._outs[pid] = self._outs.get(pid), set(outs)
        seats = self._seats.get(pid) or {}
        look = {t.get("name"): f"{t.get('type')}|{t.get('color')}" for t in trays if t.get("type") not in (None, "", "Empty")}
        noz = {t.get("name"): t["noz"] for t in trays if t.get("noz") is not None}
        for n, segs in seats.items():
            if n in look and not {"out", "until"} & set(segs[-1]):
                segs[-1]["look"] = look[n]
                if n in noz:
                    segs[-1]["noz"] = noz[n]
        for code, (unit, slot, switched) in outs.items():
            if unit is None:        # external: only when there is no doubt which holder is meant
                names = [n for n, segs in seats.items() if n.startswith("External spool")]
                if len(names) != 1:
                    continue
                name = names[0]
            else:
                name = bambu._slot_name(unit, slot)
            seg = (seats.get(name) or [None])[-1]
            if code not in (old or ()):
                self._gone.pop((pid, code), None)
            if not seg:
                continue
            if code not in (old or ()) and seg["spool_id"]:
                self._gone[pid, code] = seg["spool_id"]
            # the AMS only switches to the same type and colour, and with two nozzles the other one may hold just that as well
            here = lambda t: t.get("noz") == seg["noz"] if "noz" in seg else t.get("active")
            to = next((t["name"] for t in trays if here(t) and t.get("name") != name and look.get(t.get("name")) == seg.get("look")), None) if switched else None
            if "out" in seg:        # reported in steps: "please wait", then what came of it, then the other slot is loaded
                if to and not seg.get("to"):
                    seg["to"] = to
                continue
            if old is None or code in old:      # still the old message, the new spool may be in already (also after a restart)
                continue
            seg["out"] = progress
            if to:
                seg["to"] = to
            if seg["spool_id"]:     # else deleted since
                with db.session() as conn:
                    conn.execute("UPDATE spools SET ran_out = datetime('now','localtime'), ran_g = NULL WHERE id = ? AND status != 'empty'", (seg["spool_id"],))
                    event(conn, seg["spool_id"], "ran_out", f"{pn} · {name}" if pn else name)
            self.on_stock()

    @staticmethod
    def _walk(slot: str, seats: dict, end: float) -> list:
        """The spools a filament was printed from, one after the other: [{..., from, stop}]. One that ran out is followed
        by the next in its slot or by the one in the slot the AMS switched to; spool_id None: not known to PixxelSpool."""
        out, i, at = [], 0, 0.0
        for _ in range(50):
            segs = seats.get(slot) or []
            if i >= len(segs):
                if at < end:
                    out.append({"spool_id": None, "from": at, "stop": end})
                break
            s = segs[i]
            nxt = segs[i + 1]["from"] if i + 1 < len(segs) else end
            stop = min(end, max(at, s["out"] if "out" in s else nxt))
            out.append({**s, "from": at, "stop": stop})
            if "out" not in s and i + 1 >= len(segs) or stop >= end:
                break
            at, i = stop, i + 1
            if s.get("to"):         # the spool that sat there at that moment
                slot, there = s["to"], seats.get(s["to"]) or []
                i = next((n for n in range(len(there) - 1, -1, -1) if there[n]["from"] <= at), len(there))
                if i < len(there) and there[i].get("out", end + 1) <= at:       # that one ran out as well: the next one there
                    i += 1
        if out and out[-1]["stop"] < end:
            out.append({"spool_id": None, "from": out[-1]["stop"], "stop": end})
        return out

    @staticmethod
    def _shares(rows: list, end: float, seats: dict, at: list = ()) -> list:
        """The amounts per slot, split over the spools that were in it one after the other. end: progress at the end;
        at: see look(). "due": the share of an amount that still has to come off the spool (_due)."""
        out = []
        used = {r.get("slot") for r in rows}
        if any(len(x) > 3 for x in at):
            real = lambda p: Watcher._laid(at, p)
            seats = {slot: [{**s, **{k: real(s[k]) for k in ("from", "out") if k in s}} for s in segs] for slot, segs in seats.items()}
            end, at = real(end), [[x[0], real(x[1])] for x in at]
        with db.session() as conn:
            clean = {}
            for slot, all_segs in seats.items():
                segs = []
                for s in all_segs:
                    # a wrong guess, corrected since: it never was in there, the spool after it was
                    wrong = conn.execute(
                        "SELECT 1 FROM events WHERE spool_id = ? AND action = 'from_ams' AND ts >= ? "
                        "AND (detail LIKE 'corrected%' OR detail = 'assignment undone')", (s["spool_id"], s["at"])).fetchone()
                    if segs and segs[-1].get("wrong"):
                        s = {**s, "from": segs.pop()["from"]}
                    segs.append({**s, "wrong": True} if wrong else s)
                clean[slot] = [s for s in segs if not s.get("wrong")]
            for r in rows:
                slot = r.get("slot")
                if not clean.get(slot):
                    out.append({**r, "due": Watcher._due(conn, r["spool_id"], at, 0, end)} if r.get("spool_id") else r)
                    continue
                # switched to this slot during the print, and the printer now names this one: it began in the other
                for _ in range(len(clean)):
                    empty = min((s["out"] for s in clean.get(slot) or [] if "out" in s), default=101)      # this one itself: only a switch before that
                    was = next((n for n, segs in clean.items() if n not in used and n != slot
                                and any(s.get("to") == slot and s.get("out", 0) < empty for s in segs)), None)
                    if not was:
                        break
                    slot = was
                segs = Watcher._walk(slot, clean, end)
                for s in segs:
                    part = (s["stop"] - s["from"]) / end if end > 0 else float(s is segs[-1])
                    if part > 0 or len(segs) == 1:
                        out.append({**r, "spool_id": s["spool_id"], "grams": (r.get("grams") or 0) * (part if len(segs) > 1 else 1),
                                    "bound": s.get("bound"), "until": s.get("until"),
                                    "due": Watcher._due(conn, s["spool_id"], at, s["from"], s["stop"]) if s["spool_id"] else 1})
        return out

    def _record(self, pid: str, task: str, name: str, state: str, progress: float, raw: str = "", last: Optional[dict] = None,
                used: Optional[float] = None, skipped: int = 0) -> Optional[dict]:
        """Record the print with usage and cost for the statistics (amount per AMS slot from the print file; last: of a
        print the printer no longer knows, see _missed).
        raw: the file name as the printer reports it; a project given to the running print (#192) is taken over.
        used: its electricity (kWh), skipped: objects skipped."""
        from . import energy, jobnames, stats
        try:
            jv = last["jv"] if last else self.get_job(pid) or {}
            rows = [{"slot": r.get("slot"), "spool_id": (r.get("spool") or {}).get("id"), "grams": r.get("need_g"), "fils": r.get("fils")}
                    for r in jv.get("rows") or []]
            end = 100 if state == "finish" else progress or 0
            seats = self._seats.get(pid) or {}
            run = last["run"] if last else self._run.get(pid)
            at = (run or {}).get("at") or []
            rows = self._shares(rows, end, seats, at)
            for r in rows:          # not in storage yet: its share is its own once it is added, see stats.late_spool
                if not r.get("spool_id") and (tag := (self._tags.get(pid) or {}).get(r.get("slot"))):
                    r["tag"] = tag
            key, before = f"{task}|{date.today().isoformat()}", self._booked.get(pid)
            if before and run is not None and before[2] is run:     # this look is repeated: the same key, also after midnight
                key = before[0]
            # "copy": the print file was not readable, the amounts come from an earlier print of the same file
            # print time: the planned one, of a cancelled or failed print only the part it got to
            plan = last["min"] if last else getattr(self.get_printers().get(pid), "total_min", None)
            printed = plan if state == "finish" or not isinstance(plan, (int, float)) else round(plan * min(100, max(0, end)) / 100, 1)
            note = ("copy" if jv.get("from") else "") if rows else "file"
            with db.session(write=True) as conn:        # two prints of one spool can end at the same moment
                conn.execute("DELETE FROM seats WHERE printer = ?", (pid,))      # no longer running, also for learning.py
                new = stats.record_print(conn, key, name, state, rows, self._laid(at, progress), bambu.name_of(pid), note,
                                         raw, jobnames.get(raw).get("project", ""),
                                         printed, (run or {}).get("ended") or "")
                if new:         # all of it at once: a second try finds the print booked already
                    r = conn.execute("SELECT id, grams, ts FROM prints WHERE task = ?", (key,)).fetchone()
                    if used:
                        energy.book(conn, r["id"], used)
                    if skipped:
                        conn.execute("UPDATE prints SET skipped = ?, cut = ? WHERE id = ?", (skipped, json.dumps((run or {}).get("cut") or {}), r["id"]))
            self._saved.pop(pid, None)
            if new:
                self._booked[pid] = (key, {"id": r["id"], "grams": r["grams"], "month": str(r["ts"])[:7]}, run)
                try:
                    self._link_archive(self.get_printers().get(pid), task.split("@", 1)[0] if task.startswith("local:") else task, key)
                except sqlite3.OperationalError as e:
                    log.warning("Print not linked with its file: %s", e)
                self.on_stock()     # the pages heard of the end before it was booked
                if not note and not last and task.startswith("local:"):     # its own file was read, so the picture under its name is its own
                    stats.own_thumb(r["id"], task.split("@", 1)[0])
            if new and note in ("file", "copy"):
                # with the spools of this print: one put in or assigned after it has nothing to do with it
                threading.Thread(target=self._late, args=(pid, task, key, name, end, seats, at),
                                 daemon=True, name="late-print-file").start()
            booked = self._booked.get(pid)      # not new: booked at the last look, only its message is still to come
            return booked[1] if booked and booked[0] == key else None
        except sqlite3.OperationalError:       # the look at the end comes again, see check()
            raise
        except Exception as e:
            log.warning("Print not recorded for statistics: %s", e)
        return None

    @staticmethod
    def _link_archive(thread, task: str, key: str) -> None:
        """The recorded print (key) gets its file in the print archive, if the printer kept that of this job."""
        from . import archive, marks as printmarks
        arc = getattr(thread, "archived", None) or {}
        if arc.get("sha") and arc.get("task") == task and archive.on() and archive.path(arc["sha"]):
            with db.session() as conn:
                conn.execute("UPDATE prints SET archive = ?, plate = ? WHERE task = ?", (arc["sha"], arc["plate"], key))
                for r in conn.execute("SELECT id FROM prints WHERE task = ?", (key,)).fetchall():
                    printmarks.move(conn, r["id"], arc["sha"])
            archive.touch(arc["sha"])

    def _late(self, pid: str, task: str, key: str, name: str, end: float, seats: dict, at: list = ()) -> None:
        """A print recorded without amounts (or with those of an earlier print): read its file once more now that the
        printer is idle; tell only if that fails."""
        from . import stats
        raw_task = task.split("@", 1)[0] if task.startswith("local:") else task
        try:
            for wait in LATE_WAITS:
                time.sleep(wait)
                b = self.get_printers().get(pid)
                if not b or not b.read_late(raw_task):
                    continue
                self._link_archive(b, raw_task, key)
                if task.startswith("local:"):
                    with db.session() as conn:
                        for r in conn.execute("SELECT id FROM prints WHERE task = ?", (key,)).fetchall():
                            stats.own_thumb(r["id"], raw_task)
                jv = self.get_job(pid) or {}
                rows = self._shares([{"slot": r.get("slot"), "spool_id": None, "grams": r.get("need_g"), "fils": r.get("fils")} for r in jv.get("rows") or []], end, seats, at)
                if rows and (jv.get("task") or raw_task) == raw_task:
                    with db.session(write=True) as conn:
                        stats.fill_print(conn, key, rows, max(0.0, min(1.0, self._laid(at, end) / 100)))
                    self.on_stock()
                    return
        except Exception as e:
            log.warning("Print file read after the print: %s", e)
        if self._no_file(key):
            self.on_new()

    @staticmethod
    def _no_file(key: str = "") -> bool:
        """Say that the file of this print could not be read. No key: of all since yesterday, PixxelSpool was ended while
        it still tried (_late)."""
        with db.session() as conn:      # not those filled in by hand or removed meanwhile
            rows = conn.execute("SELECT id, ts, task, name FROM prints WHERE note = 'file' AND (task = ? OR ? = '' AND ts >= datetime('now', 'localtime', '-1 day'))",
                                (key, key)).fetchall()
        new = False
        for r in rows:
            new |= notices.add("print", f"nofile:{r['task'].rsplit('|', 1)[0]}", "Print file of {0} could not be read: amounts unknown. "
                               "Add them in Jobs › Prints.", [r["name"]], "warn", f"print:{r['id']}:{str(r['ts'])[:7]}")
        return new

    # --- filament check for the running print
    def _job(self, pid: str) -> bool:
        jv = self.get_job(pid)
        if not jv or not jv.get("active"):
            return False
        new = False
        task = str(jv.get("task") or jv.get("name"))
        if task.startswith("local:"):       # no id of its own (see _printer): its start tells it apart, also after a restart
            task += "@" + next((x[0] for x in (self._runs.get(pid) or {}).get("at") or []), "")
        for r in jv.get("rows") or []:
            if r["state"] not in ("tight", "short"):
                continue
            sp = r.get("spool") or {}
            what = _spool_name(sp) or r.get("label") or r["slot"]
            tpl = "Not enough filament: {0} ({1})" if r["state"] == "short" else "Filament running low: {0} ({1})"
            spare = r.get("spare")
            if spare:
                tpl += ". Spare is at {2}."
            where = f"{jv['printer_name']} · {r['slot']}" if jv.get("printer_name") else r["slot"]
            new |= notices.add("job", f"job:{pid}:{task}:{r['slot']}:{r['state']}", tpl,
                       [what, where, (spare or {}).get("slot_id", "")], "bad" if r["state"] == "short" else "warn",
                       f"spool:{sp['id']}" if sp.get("id") else "")
        return new

    # --- cabinet climate (Home Assistant)
    def _climate(self) -> bool:
        ha = self.get_ha()
        cl = (ha.state.get("climate") if ha else None) or {}
        if not cl:
            return False
        cabs = {c["key"]: c["name"] for c in settings.load().get("cabinets") or []}
        today = _morning_day()       # once a day, not at midnight
        new = False
        for key, v in cl.items():
            if v.get("hum") is not None and v["hum"] >= v.get("max_hum", 50):
                new |= notices.add("climate", f"hum:{key}:{today}", "Cabinet {0}: humidity {1} % (limit {2} %)",
                           [cabs.get(key, key), round(v["hum"]), v.get("max_hum", 50)], "warn", "view:storage")
        return new

    # --- spool taken out of the AMS and not put back after a while (settings.return_min, off by default)
    def _returns(self) -> bool:
        mins = int(settings.load().get("return_min") or 0)
        if not mins:
            return False
        new = False
        with db.session() as conn:
            rows = [dict(r) for r in conn.execute(
                "SELECT s.id, MAX(e.ts) AS since FROM spools s JOIN events e ON e.spool_id = s.id AND e.action = 'from_ams' "
                "WHERE s.needs_return = 1 AND s.ams_slot IS NULL GROUP BY s.id "
                "HAVING MAX(e.ts) < datetime('now', 'localtime', ?)", (f"-{mins} minutes",))]
            sps = {r["id"]: dict(conn.execute(logic.SPOOL_SELECT + " WHERE s.id = ?", (r["id"],)).fetchone()) for r in rows}
        for r in rows:
            sp = sps[r["id"]]
            new |= notices.add("removed", f"ret:{sp['id']}:{r['since']}", "Not put back yet: {0} belongs on slot {1}",
                       [_spool_name(sp), sp.get("slot_id") or "–"], "info", f"spool:{sp['id']}", buttons=lambda: taps.for_spool(sp["id"], f"ret:{sp['id']}:{r['since']}"))
        return new

    # something that lasts (too humid, battery low …): reported when it starts, again only after `days`, and at once when
    # it was fine in between. `ok` tells the two apart, so a value that hovers around the limit does not report each time.
    def _lasting(self, prefix: str, bad: bool, ok: bool, days: float) -> bool:
        if ok:
            self._fine.add(prefix)
        if not bad:
            return False
        if prefix not in self._fine:
            with db.session() as conn:
                if conn.execute("SELECT 1 FROM notices WHERE substr(key, 1, ?) = ? AND ts > datetime('now', 'localtime', ?)",
                                (len(prefix) + 1, prefix + ":", f"-{int(days * 1440)} minutes")).fetchone():
                    return False
        self._fine.discard(prefix)
        return True

    # --- AMS humidity above the limit: from the options, or by the loaded material (settings.ams_hum_max = 0)
    def _ams_humidity(self) -> bool:
        st = settings.load()
        if not st.get("ams_hum_on", True):
            return False
        new, fixed = False, int(st.get("ams_hum_max") or 0)
        printers = self.get_printers()
        for pid, b in printers.items():
            if not b or b.state.get("status") != "connected":
                continue
            units: dict = {}
            for t in b.state.get("trays") or []:
                if t.get("ams"):
                    units.setdefault(str(t.get("name") or "").split(" · ")[0], []).append(t)
            for unit, ts in units.items():
                hum = next((t["humidity"] for t in ts if isinstance(t.get("humidity"), (int, float))), None)
                if hum is None:
                    continue
                lim = fixed or ams_hum_limit(ts)
                if self._lasting(f"amshum:{pid}:{unit}", hum > lim, hum < lim - 2, 7):
                    many = len(printers) > 1     # two printers: say which one
                    new |= notices.add("climate", f"amshum:{pid}:{unit}:{_stamp()}", "{2}, {3}: humidity {0} % (limit {1} %). Check the desiccant."
                               if many else "{3}: humidity {0} % (limit {1} %). Check the desiccant.",
                               [round(hum), lim, bambu.name_of(pid), unit], "warn", "printer:" + pid)
        return new

    # --- wireless reader: battery at or below the limit from the options
    def _reader_battery(self) -> bool:
        lim = int(settings.load().get("reader_low_pct") or 0)
        if not lim:
            return False
        from . import wireless_reader
        new = False
        for r in wireless_reader.listing()["readers"]:
            bat = r["battery"]
            if bat is not None and self._lasting(f"wrbat:{r['id']}", bat <= lim and not r["charging"], bat > lim + 10 or r["charging"], 14):
                new |= notices.add("reader", f"wrbat:{r['id']}:{_stamp()}", "Reader battery low: {0} ({1} %)", [r["name"], bat], "warn", "opt:readertool")
        return new

    # --- #175: CO₂ or fine dust in the room above the limit for ROOM_MINUTES (a short peak says nothing)
    def _room(self) -> bool:
        ha = self.get_ha()
        r = (ha.state.get("room") if ha else None) or {}
        if not settings.load().get("room_notice", True) or not r:
            self._room_since = None
            return False
        co2, pm, co2_max, pm_max = r.get("co2"), r.get("pm25"), r.get("co2_max", 1000), r.get("pm25_max", 25)
        over = [x for x in (f"CO₂ {round(co2)} ppm" if co2 is not None and co2 > co2_max else "",
                            f"PM2.5 {round(pm)} µg/m³" if pm is not None and pm > pm_max else "") if x]
        if not over:
            self._room_since = None
        elif self._room_since is None:
            self._room_since = time.time()
        long_enough = bool(over) and time.time() - self._room_since >= ROOM_MINUTES * 60
        fine = (co2 is None or co2 < co2_max * .9) and (pm is None or pm < pm_max * .9)
        if not self._lasting("room", long_enough, fine, .25):
            return False
        return notices.add("room", f"room:{_stamp()}", "Air the room: {0}", [" · ".join(over)], "warn", "view:storage")

    # --- colors below their minimum stock that are not on the shopping list yet: once until there is a new spool of the color
    def _min_stock(self) -> bool:
        if not settings.load().get("min_notice", True) or not MORNING <= datetime.now().hour < EVENING \
                or time.time() - self._min_at < MIN_EVERY:
            return False
        self._min_at = time.time()
        fresh = []
        with db.session() as conn:
            for p in insights.all_insights(conn)["shopping"]["below_min"]:
                last = conn.execute("SELECT MAX(id) FROM spools WHERE product_id = ?", (p["id"],)).fetchone()[0] or 0
                key = f"min:{p['id']}:{last}:{p['want']}"
                if conn.execute("INSERT OR IGNORE INTO notices (kind, key, level, title, args, read, hidden) "
                                "VALUES ('minstock', ?, 'info', '', '[]', 1, 1)", (key,)).rowcount:     # remembered without an entry of its own
                    fresh.append(p)
        if not fresh:
            return False
        names = ", ".join(_spool_name(p) for p in fresh[:3]) + (" …" if len(fresh) > 3 else "")
        return notices.add("minstock", f"mingrp:{_stamp()}", "Below the minimum stock: {0}" if len(fresh) == 1 else "{1} colors below the minimum stock: {0}",
                   [names, len(fresh)], "warn", "shop:")

    # an order recorded by hand: a week later, remind to add the shop invoice (settings of the page Shopping, can be
    # switched off). The reminder goes away by itself once the invoice is added or the order is deleted.
    def _invoice(self) -> bool:
        st = settings.load()
        want, today = [], date.today()
        if st.get("invoice_remind", True):
            for o in st.get("orders") or []:
                if not isinstance(o, dict) or o.get("kind") in ("other", "shop") or o.get("imported") or o.get("invoice"):
                    continue
                try:
                    days = (today - date.fromisoformat(str(o.get("date") or "")[:10])).days
                except ValueError:
                    continue
                if INVOICE_AFTER <= days <= INVOICE_UNTIL:
                    want.append(o)
        days: dict = {}                      # several orders on one day (one shop order split up): one reminder
        for o in want:
            days.setdefault(str(o["date"])[:10], []).append(o)
        keys = [f"invoice:{d}" for d in days]
        with db.session() as conn:
            marks = ",".join("?" * len(keys)) or "''"
            gone = conn.execute(f"DELETE FROM notices WHERE kind = 'invoice' AND hidden = 0 AND key NOT IN ({marks})",
                                keys).rowcount
            # one of several orders of a day got its invoice (or was deleted): the reminder names those left
            for d, os_ in days.items():
                one = len(os_) == 1
                gone += conn.execute("UPDATE notices SET title = ?, args = ?, link = ? WHERE key = ? AND hidden = 0 AND (args != ? OR link != ?)",
                                     ("Add the invoice for your order of {0}" if one else "Add the invoices for your {1} orders of {0}",
                                      json.dumps([d] if one else [d, len(os_)]), f"order:{os_[0]['id']}", f"invoice:{d}",
                                      json.dumps([d] if one else [d, len(os_)]), f"order:{os_[0]['id']}")).rowcount
        new = gone > 0
        if MORNING <= datetime.now().hour < EVENING:
            for d, os_ in days.items():
                if len(os_) == 1:
                    new |= notices.add("invoice", f"invoice:{d}", "Add the invoice for your order of {0}", [d], "info", f"order:{os_[0]['id']}")
                else:
                    new |= notices.add("invoice", f"invoice:{d}", "Add the invoices for your {1} orders of {0}", [d, len(os_)], "info", f"order:{os_[0]['id']}")
        return new

    # spare parts: below their minimum, or one mounted longer (in print hours) than it should last
    def _parts(self) -> bool:
        if not MORNING <= datetime.now().hour < EVENING:
            return False
        new = False
        with db.session() as conn:
            parts = spareparts.parts_view(conn)
            for p in parts:         # in stock again: the next time it runs low is news again
                if not p["low"]:
                    conn.execute("DELETE FROM notices WHERE kind = 'parts' AND key LIKE ?", (f"parts:{p['id']}:%",))
        for p in parts:
            if p["low"]:
                new |= notices.add("parts", "parts:" + p["id"] + ":" + str(p.get("qty")), "Spare part running low: {0} ({1} left)",
                           [p["name"], p.get("qty") or 0], "info", "opt:parttool")
            for m in p["mounted"] if p["worn"] else []:
                if m["hours"] >= float(p.get("life") or 0):
                    new |= notices.add("parts", "wear:" + m["id"], "Time to replace {0} on {1}: {2} print hours", [p["name"], m["printer"], int(m["hours"])],
                               "info", "opt:parttool")
        return new

    # the monthly budget for orders: a notice at 90 % and once it is used up (each once a month)
    def _budget(self) -> bool:
        st = settings.load()
        b = insights.budget_month(st)
        if b["budget"] <= 0 or b["spent"] < b["budget"] * 0.9:
            return False
        full = b["spent"] >= b["budget"]
        args = [insights.money_txt(b["spent"], st), insights.money_txt(b["budget"], st)]
        key = f"budget:{b['month']}:{b['budget']:g}"        # a changed budget counts anew
        if full:
            return notices.add("budget", key + ":full", "Monthly budget used up: {0} of {1}", args, "warn", "opt:ordertool")
        return notices.add("budget", key + ":near", "90 % of your monthly budget used: {0} of {1}", args, "info", "opt:ordertool")

    # F: the time in the dryer is over
    def _dryer(self) -> bool:
        with db.session() as conn:
            done = drying.dryer_done(conn)
        new = False
        for sp in done:
            new |= notices.add("dry", f"dryerdone:{sp['id']}:{sp['dryer_until']}", "Drying finished: {0}", [_spool_name(sp)], "ok", f"spool:{sp['id']}",
                       push_too=False)   # no immediate action needed, so only in the bell
        return new

    # a drying in the AMS is over: which spools count as dried now (only in the bell)
    def _dried(self) -> bool:
        new = False
        for d in self._dry.take():
            yes, no = (", ".join(_spool_name(sp) for sp in d[k]) for k in ("dried", "not"))
            title, args = ("Drying finished in {0}. Dried: {1}. Too short or too cool for: {2}", [d["ams"], yes, no]) if yes and no else \
                ("Drying finished in {0}. Dried: {1}", [d["ams"], yes]) if yes else ("Drying finished in {0}. Too short or too cool for: {1}", [d["ams"], no])
            new |= notices.add("dry", f"amsdried:{d['id']}", title, args, "ok" if yes else "info", f"spool:{(d['dried'] or d['not'])[0]['id']}", push_too=False)
        return new

    # --- stock: spools almost empty, drying recommended (once per spool)
    def _stock(self) -> bool:
        st = settings.load()
        with db.session() as conn:
            low = shoplist.shopping(conn, st)["low"]
            dry = drying.drying(conn, st)
        new = False
        # E: check the desiccant of cans and boxes every x weeks (only in the bell and under Today, never as push)
        for c in st.get("containers") or []:
            if c.get("check_weeks"):
                last = c.get("checked_at") or ""
                due = not last or (date.today() - date.fromisoformat(last)).days >= c["check_weeks"] * 7
                if due:
                    new |= notices.add("care", f"desiccant:{c['id']}:{last}", "Check the desiccant: {0}", [c.get("name") or {"can": "Can", "box": "Dry box"}.get(c["kind"], "Can")], "info", "opt:contstool")
        for sp in low:
            new |= notices.add("stock", f"low:{sp['id']}", "Spool almost empty: {0} ({1} %), no spare in storage",
                       [_spool_name(sp), round(sp["remain_pct"])], "warn", f"spool:{sp['id']}")
        fresh = [sp for sp in dry if not _exists(f"dry:{sp['id']}:{sp.get('dried_at') or sp.get('opened_at')}")]
        if fresh and datetime.now().hour >= MORNING:
            for sp in fresh:
                with db.session() as conn:   # remember the key without showing a separate entry
                    conn.execute("INSERT OR IGNORE INTO notices (kind, key, level, title, args, read, hidden) "
                                 "VALUES ('dry', ?, 'info', '', '[]', 1, 1)", (f"dry:{sp['id']}:{sp.get('dried_at') or sp.get('opened_at')}",))
            names = ", ".join(_spool_name(sp) for sp in fresh[:3]) + (" …" if len(fresh) > 3 else "")
            new |= notices.add("dry", f"drygrp:{date.today().isoformat()}:{fresh[0]['id']}",
                       "Drying recommended: {0}" if len(fresh) == 1 else "Drying recommended for {1} spools: {0}",
                       # #191: a tap opens the spool; several: the list "Drying recommended" in the storage
                       [names, len(fresh)], "info", f"spool:{fresh[0]['id']}" if len(fresh) == 1 else "dry:")
        return new


    # --- new version on GitHub (once a day, can be switched off); security releases install themselves on the Pi
    def _update(self) -> bool:
        if not settings.load().get("update_check", True):
            return False
        from . import host, updater
        if host.KIND == "haapp":      # Home Assistant shows app updates itself, once the app repository has them
            return False
        info = updater.check()
        if not info.get("available"):
            return False
        sec = info.get("security")
        if sec and host.KIND == "pi":
            try:
                if updater.auto_security(host.restart if host.can_restart() else None):
                    return notices.add("update", f"autoupd:{sec}", "Installing security update {0} automatically …", [sec],
                               "info", "opt:updatetool")
            except ValueError as e:
                log.warning("Automatic security update: %s", e)
        if sec:
            return notices.add("update", f"secupdate:{sec}", "Security update available: PixxelSpool {0}. Please install it soon.",
                       [info["latest"]], "warn", "opt:updatetool")
        return notices.add("update", f"update:{info['latest']}", "Update available: PixxelSpool {0}", [info["latest"]],
                   "info", "opt:updatetool")

    # --- newer firmware for a printer (firmware.py): one entry per version, also for several printers of a model
    def _firmware(self) -> bool:
        from . import firmware
        if not settings.load().get("update_check", True):
            return False
        firmware.refresh()
        found: dict = {}
        for pid, t in list(self.get_printers().items()):
            f = firmware.check(t.snapshot(), bambu.model_name((bambu.get(pid) or {}).get("serial") or ""))
            if f and f["new"]:
                found.setdefault(f["new"], []).append((pid, bambu.name_of(pid), f["now"]))
        new = False
        for v, ps in found.items():
            with db.session() as conn:      # each printer once per version: the key names those the notice was about
                told = {x for r in conn.execute("SELECT key FROM notices WHERE substr(key, 1, ?) = ?", (len(v) + 4, f"fw:{v}:")) for x in r["key"][len(v) + 4:].split("+")}
            ps = [x for x in ps if x[0] not in told]
            if not ps:
                continue
            names, now = ", ".join(sorted(n for _, n, _ in ps)), ", ".join(sorted({x for _, _, x in ps}))
            new |= notices.add("update", f"fw:{v}:" + "+".join(sorted(x[0] for x in ps)), "Newer firmware for {0}: {1} (installed: {2})", [names, v, now], "info", "opt:bambutool")
        return new

    # --- a new version needs a new system step from install.sh (host.SETUP_LEVEL)
    def _setup(self) -> bool:
        from . import host
        if host.KIND != "pi" or host.setup_level() >= host.SETUP_LEVEL:
            return False
        return notices.add("update", f"setup:{host.SETUP_LEVEL}",
                   "Please refresh the setup once: run ./install.sh again in the PixxelSpool folder on the Pi.", [],
                   "warn", "opt:updatetool")

    # --- the nightly backup on this device failed: noted at night (daily_backup.py), told in the morning
    def _nightly(self) -> bool:
        if datetime.now().hour < MORNING:
            return False
        key = f"nightly-night:{date.today().isoformat()}"
        with db.session() as conn:
            r = conn.execute("SELECT id, args FROM notices WHERE key = ? AND kind = 'backup'", (key,)).fetchone()
            if not r:
                return False
            conn.execute("UPDATE notices SET key = key || '#' || id WHERE id = ?", (r["id"],))
        y, w, _ = date.today().isocalendar()
        return notices.add("backup", f"nightly:{y}-{w}", "Nightly backup failed: {0}", json.loads(r["args"] or "[]"), "warn", "opt:backuptool")

    # --- the nightly network backup failed: once, and again every week while it keeps failing. It runs at night, so
    # the message waits for the morning
    def _offsite(self) -> bool:
        from . import offsite
        f = offsite.failed()
        if not f or datetime.now().hour < MORNING:
            return False
        try:
            days = (datetime.fromisoformat(f["ts"]) - datetime.fromisoformat(f["since"])).days
        except (KeyError, ValueError):
            return False
        return notices.add("backup", f"offsite:{f['since']}:{days // 7}", "Network backup failed: {0}", [f.get("error") or "?"],
                   "warn", "opt:offsitetool")

    # --- the update guard went back to the old version (guard.py)
    def _rollback(self) -> bool:
        from . import guard
        r = guard.rollback_result()
        if not r or r.get("seen"):
            return False
        guard.mark_seen()
        if r.get("ok"):
            return notices.add("update", f"rollback:{r.get('to')}:{int(r.get('ts') or 0)}",
                       "Version {0} did not start. PixxelSpool went back to {1} by itself; your data is unchanged.",
                       [r.get("to"), r.get("from")], "warn", "opt:updatetool")
        return notices.add("update", f"rollbackfail:{r.get('to')}:{int(r.get('ts') or 0)}",
                   "Version {0} had trouble starting and going back to {1} did not work. Please check the log.",
                   [r.get("to"), r.get("from")], "bad", "opt:updatetool")
