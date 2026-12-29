"""Wireless scale: an ESP32 with a load cell (HX711), an NFC reader (PN532) and a small touch display (e.g. a CYD).

It is a wireless reader (wireless_reader.py) that can also weigh: it pairs the same way and signs in with the same
token. On top of hello and scan it may only

  - page through the spools, a few at a time, to pick one on its display      GET  /api/wreader/spools
  - find one spool by its id or by the tag on it                               POST /api/wreader/lookup
  - report the weight of a spool on the scale (spool plus filament, gross)     POST /api/wreader/weigh

The other way round, "Weigh" at a spool in PixxelSpool sends that spool to its display (pick). The scale saves by itself once
a spool was chosen, here or there, and the weight is steady: always the scale, so nothing is saved twice.

Everything it shows comes from here, so the display never needs new firmware for new spools. Answers are small on
purpose: an ESP32 without PSRAM parses them with little memory.
"""
from __future__ import annotations

import sqlite3
import time
from typing import Callable, Optional

from . import brands, db, scales, wireless_reader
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


REFUSED = {"too light": "Lighter than the empty spool", "too heavy": "Too heavy for this spool", "empty": "This spool is marked as empty"}


class Refused(InventoryError):
    """This weight can't be the one of this spool. why: a key of REFUSED, the display has its own words for it."""

    def __init__(self, why: str):
        super().__init__(REFUSED.get(why, "The weight was not taken"))
        self.why = why


def weigh(r: dict, spool_id, gross_g) -> dict:
    """The scale r weighed a spool with its empty spool (gross). PixxelSpool takes off the tare it shows for the spool
    (tare_g in compact()), so the display and PixxelSpool always agree. Goes the way of the PixxelScale (scales.weigh): the
    pages say so and offer to undo it. To the gram, and without asking: somebody chose this spool for it."""
    try:
        sid = int(spool_id)
    except (TypeError, ValueError):
        raise InventoryError("Spool not found")
    try:
        g = round(float(gross_g))
    except (TypeError, ValueError, OverflowError):
        raise InventoryError("Please enter the weight in grams")
    with db.session() as conn:
        get_spool(conn, sid)
    with scales._lock:
        res = scales.weigh({**r, "step": 1, "popup": False}, sid, g, force=True, show=True)
        undo = scales._state(r["id"]).get("undo")
    if "rest_g" not in res:
        raise Refused(res.get("weigh") or "")
    with db.session() as conn:
        out = {"spool": compact(get_spool(conn, sid)), "rest_g": res["rest_g"], "pct": res["pct"], "gross_g": g}
    if undo and undo["spool"] == sid:
        on_weighed(undo, res["rest_g"])
    return out


# ---------------------------------------------------------------- a spool chosen in PixxelSpool ("Weigh"), and the live weight

PICK_S = 180        # so long a spool chosen in PixxelSpool waits for its weight (as in the firmware, auto_save.h)
FAST_S = 20         # so long the scale reports every second after a page asked for its weight
SEEN_S = 25         # not heard from for this long: it is off (it reports every 10 s)
LOAD_G = 60         # less than this: nothing lies on it (as in the firmware, auto_save.h)
# set by api/audit.py: (a stock check that weighs is running, the spool it wants on the scale next), and what a weight changed
wanted: Callable[[], tuple] = lambda: (False, None)
on_weighed: Callable[[dict, int], None] = lambda undo, rest_g: None
_st: dict = {}      # scale id -> {"g", "steady", "seen", "fast_until", "pick": {"n", "spool", "until", "by"},
                    #   "done" (the spool on it is saved already)} (not saved)


def _state(rid: str) -> dict:
    return _st.setdefault(rid, {})


def ready(rid: str) -> bool:
    """On, and calibrated: only then it sends its weight."""
    st = _st.get(rid) or {}
    return time.time() - st.get("seen", 0) < SEEN_S and st.get("g") is not None


def heard(r: dict, w) -> dict:
    """The weight in a hello ({"g": 812 or null, "steady": bool}). Returns what the answer holds besides the usual: the spool
    chosen in PixxelSpool, again and again until it was weighed (the scale knows by "n" that it has it), and how long to
    report every second."""
    if not isinstance(w, dict):
        return {}
    st, now, g = _state(r["id"]), time.time(), w.get("g")
    good = isinstance(g, (int, float)) and not isinstance(g, bool) and -20000 < g < 20000
    st.update(seen=now, g=round(g) if good else None, steady=good and w.get("steady") is True)
    if not r.get("cyd"):
        wireless_reader.keep(r, cyd=True)
    if good:
        _follow(r["id"], st, now)
    out, p = {}, st.get("pick")
    if p and now < p["until"]:
        if p["spool"] is None:
            out["pick"] = {"n": p["n"], "spool": None}
        else:
            with db.session() as conn:
                sp = find_by_id(conn, p["spool"])
            if sp:
                out["pick"] = {"n": p["n"], "spool": sp}
    if st.get("fast_until", 0) > now:
        out["fast"] = FAST_S
    return out


def _follow(rid: str, st: dict, now: float) -> None:
    """A stock check that weighs: the spool of the slot it is at goes to the display by itself, while its page is open. Never
    while a spool lies there whose weight is not saved yet: it would be saved for the next one."""
    if st["g"] < LOAD_G:
        st["done"] = False
    p = st.get("pick")
    p = p if p and now < p["until"] else None
    if p and p.get("by") != "audit":        # chosen at a spool ("Weigh"): that one first
        return
    on, sid = wanted()
    has = p["spool"] if p else None
    if not on:
        if has:
            pick(rid, None, "audit")
    elif sid != has and (st["g"] < LOAD_G or st.get("done")) and (sid is None or st.get("fast_until", 0) > now):
        pick(rid, sid, "audit")


def pick(rid: str, spool_id: Optional[int], by: str = "") -> None:
    """This spool is the one that is weighed next (None: no longer). by: "audit" = the stock check chose it."""
    st, now = _state(rid), time.time()
    last = st.get("pick")
    if spool_id is None and not (last and last["spool"] and now < last["until"]):
        return
    st["pick"] = {"n": max(int(now), (last or {}).get("n", 0) + 1), "spool": spool_id, "until": now + PICK_S, "by": by}
    st["fast_until"] = now + FAST_S


def weighed(rid: str) -> None:
    st = _state(rid)
    st.pop("pick", None)
    st["done"] = True


def refused(rid: str) -> None:
    """The weight can't be right: a stock check sends its spool again once the scale is empty, the display saves once per choice."""
    st = _state(rid)
    if (st.get("pick") or {}).get("by") == "audit":
        st.pop("pick")


def tag_read(rid: str) -> None:
    """Another spool lies there, known by its tag: its weight comes first."""
    _state(rid)["done"] = False


def watched(rid: str) -> bool:
    """A page is showing its weight, so it already reports every second."""
    return _state(rid).get("fast_until", 0) > time.time()


def live(rid: str) -> dict:
    """The weight right now, for a window that shows it; from now on the scale reports every second."""
    st = _state(rid)
    st["fast_until"] = time.time() + FAST_S
    on = ready(rid)
    return {"ready": on, "grams": st.get("g") if on else None, "steady": on and bool(st.get("steady"))}
