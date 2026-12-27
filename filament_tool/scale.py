"""Wireless scale: an ESP32 with a load cell (HX711), an NFC reader (PN532) and a small touch display (e.g. a CYD).

It is a wireless reader (wireless_reader.py) that can also weigh: it pairs the same way and signs in with the same
token. On top of hello and scan it may only

  - page through the spools, a few at a time, to pick one on its display      GET  /api/wreader/spools
  - find one spool by its id or by the tag on it                               POST /api/wreader/lookup
  - report the weight of a spool on the scale (spool plus filament, gross)     POST /api/wreader/weigh

Everything it shows comes from here, so the display never needs new firmware for new spools. Answers are small on
purpose: an ESP32 without PSRAM parses them with little memory.
"""
from __future__ import annotations

import sqlite3
from typing import Optional

from . import brands, db
from .logic import SPOOL_SELECT, InventoryError, get_spool

PER_DEFAULT = 6
PER_MAX = 12
NAME_MAX = 32       # characters; a 2.8" display has room for about this much on one line
SORTS = {
    # in use first, then the most recently weighed, then the rest by id: what is on the scale is usually near the top
    "recent": "CASE s.status WHEN 'in_use' THEN 0 ELSE 1 END, s.measured_at IS NULL, s.measured_at DESC, s.id",
    # by id only: a spool keeps its page while new spools are added at the end
    "id": "s.id",
}


def _hex(sp: dict) -> str:
    """RRGGBB without "#"; grey when the colour is unknown, so the display always has something to fill."""
    h = str(sp.get("hex") or "").lstrip("#")
    return h[:6].upper() if len(h) >= 6 else "808080"


def _short(text: str) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= NAME_MAX else text[:NAME_MAX - 1] + "…"


def compact(sp: dict) -> dict:
    """What the display needs of a spool, nothing more."""
    net = brands.net_g(sp)
    held = sp.get("remain_pct")     # tenths of a percent since 1.5
    tare = brands.tare_g(sp)
    rest = None if held is None else round(net * held / 100)
    measured = sp.get("measured_g")
    if held is not None and measured is not None:
        exact = max(0, int(measured) - tare)
        if max(0.0, min(100.0, round(exact * 100 / net, 1))) == round(held, 1):      # nothing changed since the last weighing: whole grams
            rest = exact
    # a whole number, the display reads nothing else; as shownPct in static/js/list.js: 100 is for unopened ones
    pct = None if held is None else max(0, min(99 if sp.get("opened_at") or sp.get("ams_slot") or measured is not None else 100, int(held + 0.5)))
    line = sp.get("line") or ""
    brand = sp.get("brand") or ""
    name = line if not brand or line.lower().startswith(brand.lower()) else f"{brand} {line}"
    return {
        "id": sp["id"],
        "name": _short(name),
        "color": _short(sp.get("color_name") or ""),
        "hex": _hex(sp),
        "material": db.material(line) or "",
        "pct": pct,             # null: never weighed and no AMS reading
        "rest_g": rest,
        "net_g": net,
        "tare_g": tare,
        "status": sp.get("status"),
    }


def page(conn: sqlite3.Connection, page_no=1, per=PER_DEFAULT, material: str = "", sort: str = "recent") -> dict:
    """One page of the spools that are not used up. page_no counts from 1; a page past the end gives the last one."""
    try:
        per = max(1, min(PER_MAX, int(per)))
    except (TypeError, ValueError):
        per = PER_DEFAULT
    try:
        page_no = max(1, int(page_no))
    except (TypeError, ValueError):
        page_no = 1
    rows = [dict(r) for r in conn.execute(
        SPOOL_SELECT + " WHERE s.status != 'empty' ORDER BY " + SORTS.get(sort, SORTS["recent"])).fetchall()]
    mat = (material or "").strip().upper()
    if mat:
        rows = [r for r in rows if db.material(r.get("line") or "") == mat]
    total = len(rows)
    pages = max(1, -(-total // per))
    page_no = min(page_no, pages)
    chunk = rows[(page_no - 1) * per: page_no * per]
    return {"page": page_no, "pages": pages, "per": per, "total": total, "spools": [compact(r) for r in chunk]}


def materials(conn: sqlite3.Connection) -> list:
    """Materials of the spools that are not used up, for a filter row on the display."""
    found = {db.material(r[0] or "") for r in conn.execute(
        "SELECT l.name FROM spools s JOIN products p ON p.id = s.product_id JOIN lines l ON l.id = p.line_id "
        "WHERE s.status != 'empty'")}
    return sorted(m for m in found if m)


def find_by_id(conn: sqlite3.Connection, spool_id) -> Optional[dict]:
    try:
        sid = int(spool_id)
    except (TypeError, ValueError):
        return None
    try:
        return compact(get_spool(conn, sid))
    except InventoryError:
        return None


def find_by_tag(conn: sqlite3.Connection, tag: dict) -> Optional[dict]:
    """tag: what wireless_reader.parse_scan made of a scan. Bambu spools are known by their tray UUID, spools with a
    retrofitted sticker by "NFC-<UID>" (reader.plain_tag). Only looks: unlike a scan, nothing is stored or moved."""
    uid = tag.get("tray_uid")
    if not uid:
        return None
    r = conn.execute(SPOOL_SELECT + " WHERE s.tray_uid = ?", (uid,)).fetchone()
    return compact(dict(r)) if r is not None else None


def weigh(conn: sqlite3.Connection, spool_id, gross_g, src: str = "hand") -> dict:
    """The scale weighed a spool with its empty spool (gross). PixxelSpool takes off the tare it shows for the spool
    (tare_g in compact()), so the display and PixxelSpool always agree.
    src: this scale, only its own weights are compared with each other (learning.py)."""
    try:
        sid = int(spool_id)
    except (TypeError, ValueError):
        raise InventoryError("Spool not found")
    try:
        g = round(float(gross_g))
    except (TypeError, ValueError):
        raise InventoryError("Please enter the weight in grams")
    res = brands.weigh(conn, sid, g, src=src)
    return {"spool": compact(res["spool"]), "rest_g": res["rest_g"], "pct": res["pct"], "gross_g": g}
