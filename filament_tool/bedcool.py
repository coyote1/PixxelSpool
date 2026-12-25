"""The bed after a print: a second push "take off the print" once it has cooled down, and how long that takes.

Each finished print is a row in the table "cooldowns": open while the bed is still warm, afterwards with the seconds it
took. From these PixxelSpool tells the next time how long it will take (eta), per printer and temperature of the bed.
"""
from __future__ import annotations

import statistics
import time
from typing import Optional

from . import db, push

COOL_C = 35              # °C: a print comes off the plate by itself
MAX_S = 2 * 3600         # it is not waited longer than this for the bed
BLIND_S = 120            # a printer that is off this long: the message comes when the bed should be cool
OLD_S = 12 * 3600        # PixxelSpool was off for that long: too late for a push
GAP_S = 180              # not looked at the bed for this long: the time it took is not known
WARM_C = 40              # a bed that was hardly warm teaches nothing
NEAR_C = 5               # prints whose bed was as warm as this one, give or take
LEARN, KEEP = 3, 20      # so many are needed for an estimate, so many are kept for each printer


def eta(conn, pid: str, bed) -> Optional[float]:
    """Seconds this printer's bed usually takes to cool down from this temperature; None: not known yet."""
    if not isinstance(bed, (int, float)) or bed < WARM_C:
        return None
    v = [r["secs"] for r in conn.execute("SELECT secs FROM cooldowns WHERE pid = ? AND secs IS NOT NULL AND ABS(start - ?) <= ? "
                                         "ORDER BY id DESC LIMIT 7", (pid, bed, NEAR_C))]
    return statistics.median(v) if len(v) >= LEARN else None


def eta_text(pid: str, bed) -> list:
    """The same for the push "print finished", in steps of 5 minutes: [] or [(text, minutes)]."""
    with db.session() as conn:
        s = eta(conn, pid, bed)
    return [("Bed cool in about {0} min", max(5, 5 * round(s / 300)))] if s else []


class Beds:
    """Follows the beds of all printers; look() at every pass of the notices thread."""

    def __init__(self, next_job):
        self._next = next_job       # printer id -> name of what is next in its queue, or ""
        self._eye: dict = {}        # printer id -> [row, when its bed was seen last]: watched without a gap since the end
        self._blind: dict = {}      # printer id -> since when its bed is not known

    def ended(self, pid: str, name: str, pn: str, task: str, bed) -> None:
        """A print is finished. Nothing to wait for if its bed is cool already and "print finished" said all."""
        with db.session() as conn:
            conn.execute("DELETE FROM cooldowns WHERE pid = ? AND secs IS NULL", (pid,))
            if isinstance(bed, (int, float)) and bed <= COOL_C and "print" in push.kinds():
                return
            row = conn.execute("INSERT INTO cooldowns (pid, printer, name, task, at, start) VALUES (?, ?, ?, ?, ?, ?)",
                               (pid, pn, name, task, time.time(), bed)).lastrowid
        self._eye[pid] = [row, time.monotonic()]
        self._blind.pop(pid, None)

    def waits(self, pid: str) -> bool:
        """Will the push "take off the print" still come?"""
        with db.session() as conn:
            return "takeoff" in push.kinds() and conn.execute("SELECT 1 FROM cooldowns WHERE pid = ? AND secs IS NULL", (pid,)).fetchone() is not None

    def forget(self, conn, pid: str) -> None:
        conn.execute("DELETE FROM cooldowns WHERE pid = ?", (pid,))
        self._eye.pop(pid, None)
        self._blind.pop(pid, None)

    def anew(self) -> None:
        """A backup was restored, see watcher.Watcher.anew."""
        self._eye.clear()
        self._blind.clear()

    def look(self, pid: str, snap: Optional[dict], busy: bool) -> None:
        """snap: the last report of the printer, None if it is not connected. busy: the next print runs."""
        with db.session() as conn:
            r = conn.execute("SELECT * FROM cooldowns WHERE pid = ? AND secs IS NULL ORDER BY id DESC LIMIT 1", (pid,)).fetchone()
            say = self._over(conn, r, snap or {}, busy) if r else None
            if say is None:
                return
            if say == "cool" and self._watched(r) and (r["start"] or 0) >= WARM_C:
                conn.execute("UPDATE cooldowns SET secs = ?, name = '', task = '' WHERE id = ?", (round(time.time() - r["at"]), r["id"]))
                conn.execute("DELETE FROM cooldowns WHERE pid = ? AND id NOT IN (SELECT id FROM cooldowns WHERE pid = ? ORDER BY id DESC LIMIT ?)", (pid, pid, KEEP))
            conn.execute("DELETE FROM cooldowns WHERE pid = ? AND secs IS NULL", (pid,))
        self._eye.pop(pid, None)
        self._blind.pop(pid, None)
        if say:
            self._tell(r, "" if say == "blind" else pid, say == "cool")

    def _watched(self, r) -> bool:
        """Was the bed looked at without a gap since the end of the print?"""
        eye, now = self._eye.get(r["pid"]), time.monotonic()
        if not eye or eye[0] != r["id"] or now - eye[1] > GAP_S:
            self._eye.pop(r["pid"], None)
            return False
        eye[1] = now
        return True

    def _over(self, conn, r, snap: dict, busy: bool) -> Optional[str]:
        """None: wait on. "": over, nothing to say. Else say it: "cool" as measured, "late" (it takes too long), "blind" (printer off)."""
        pid, took, bed = r["pid"], time.time() - r["at"], snap.get("bed_temper")
        if busy or took > OLD_S:        # the next print runs: the plate is clear
            return ""
        if not isinstance(bed, (int, float)):
            gone = time.monotonic() - self._blind.setdefault(pid, time.monotonic())
            return "blind" if gone > BLIND_S and took > (eta(conn, pid, r["start"]) or MAX_S) else None
        self._blind.pop(pid, None)
        if bed <= COOL_C:
            return "cool"
        self._watched(r)
        if took <= MAX_S:
            return None
        return "" if snap.get("bed_target_temper") else "late"      # somebody heats the bed, or it is a warm room

    def _tell(self, r, camera: str = "", cool: bool = False) -> None:
        nxt = self._next(r["pid"])
        push.notify("takeoff", "Take the print off {1}: {0}" if r["printer"] else "Take off the print: {0}", [r["name"], r["printer"]], "ok",
                    "queue:" if nxt else "", f"takeoff:{r['task']}", camera,
                    more=[*([("The bed has cooled down",)] if cool else []), *([("Next in the queue: {0}", nxt)] if nxt else [])])
