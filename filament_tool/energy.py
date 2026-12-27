"""Electricity of a print, from a plug with a meter in Home Assistant (Bambu Lab printers do not report theirs).

A sensor in kWh is chosen per printer (option "meters"). While a print runs its growth is added up in the table "energy",
so a restart of PixxelSpool or a meter that starts at 0 again does not spoil it; at the end the sum goes to the print
with the price per kWh of that day (prints.kwh, prints.power_cost). A print whose start was not seen gets none.
"""
from __future__ import annotations

import logging
import sqlite3
import time
from typing import Optional

log = logging.getLogger("energy")
UNITS = {"Wh": 0.001, "kWh": 1.0, "MWh": 1000.0}
MAX_KW = 4.0            # more than a plug can deliver: such a jump is the meter's, not the printer's
START_PCT = 3           # up to here a print counts from its start (Home Assistant was not ready the moment it began)


def kwh(state: Optional[dict]) -> Optional[float]:
    """The reading of an energy sensor in kWh, None when there is none."""
    k = UNITS.get(str(((state or {}).get("attributes") or {}).get("unit_of_measurement") or ""))
    try:
        v = float((state or {}).get("state"))
    except (TypeError, ValueError):
        return None
    return round(v * k, 5) if k and 0 <= v < 1e12 else None


def meters(states: list) -> list:
    """Energy sensors for the pickers in the options."""
    out = []
    for st in states:
        a = st.get("attributes") or {}
        if st["entity_id"].startswith("sensor.") and a.get("unit_of_measurement") in UNITS and a.get("device_class") == "energy":
            out.append({"entity": st["entity_id"], "name": str(a.get("friendly_name") or st["entity_id"]), "state": st.get("state"),
                        "unit": a["unit_of_measurement"]})
    return sorted(out, key=lambda x: x["name"].lower())


def grown(last: float, value: float, secs: float, name: str) -> Optional[float]:
    """What a meter grew by between two readings, None when it has not moved."""
    if value == last or last - 0.5 < value < last and value >= last * 0.5:
        return None     # nothing used; a small step back is an older reading that came late, or rounding
    d = value - last
    if d < 0:           # a meter that began again at 0 (a new day, a power cut)
        d = value if value < last * 0.5 else 0.0
    if d > MAX_KW * max(0.0, secs) / 3600 + 0.05:
        log.info("Meter of %s jumped by %.2f kWh: not counted", name, d)
        return 0.0
    return d


def count(conn: sqlite3.Connection, pid: str, task: str, entity: str, value: Optional[float], begin: bool, now: Optional[float] = None) -> None:
    """A reading during the print. begin: the print is at its start, so it may be counted from here."""
    now = now or time.time()
    r = conn.execute("SELECT * FROM energy WHERE printer = ?", (pid,)).fetchone()
    if r and (r["task"] != task or r["entity"] != entity):
        conn.execute("DELETE FROM energy WHERE printer = ?", (pid,))
        r = None
    if value is None:
        return
    if not r:
        if begin:
            conn.execute("INSERT INTO energy (printer, task, entity, last, used, at) VALUES (?, ?, ?, ?, 0, ?)", (pid, task, entity, value, now))
        return
    d = grown(r["last"], value, now - r["at"], pid)
    if d is None:
        return
    conn.execute("UPDATE energy SET last = ?, used = used + ?, at = ? WHERE printer = ?", (value, d, now, pid))


def finish(conn: sqlite3.Connection, pid: str, task: str) -> Optional[float]:
    """The print is over: what it used in kWh, None when its start was not seen or the meter never moved."""
    r = conn.execute("SELECT task, used FROM energy WHERE printer = ?", (pid,)).fetchone()
    conn.execute("DELETE FROM energy WHERE printer = ?", (pid,))
    return round(r["used"], 4) if r and r["task"] == task and r["used"] > 0 else None


def price() -> float:
    from . import settings
    return float(settings.load().get("kwh_price") or 0)


def book(conn: sqlite3.Connection, print_id: int, used: float) -> None:
    p = price()
    conn.execute("UPDATE prints SET kwh = ?, power_cost = ? WHERE id = ?", (used, round(used * p, 4) if p else None, print_id))


def fill(conn: sqlite3.Connection) -> None:
    """Prints and dryings measured before a price was entered get their cost with the first one."""
    p = price()
    for t in ("prints", "dryings") if p else ():
        # looked for first: an UPDATE takes the write lock, also when there is nothing to do
        if conn.execute(f"SELECT 1 FROM {t} WHERE kwh IS NOT NULL AND power_cost IS NULL LIMIT 1").fetchone():
            conn.execute(f"UPDATE {t} SET power_cost = ROUND(kwh * ?, 4) WHERE kwh IS NOT NULL AND power_cost IS NULL", (p,))
