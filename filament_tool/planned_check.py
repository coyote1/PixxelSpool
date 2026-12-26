"""Could a planned print (planned.py) start at its time with what lies in the AMS? Looked at while it waits, so that the
notice comes while there is still time to do something: is enough of every filament there (what prints now and what is
planned before it use some of it, too), is it loaded, at the right nozzle, and is the nozzle the one it was sliced for. A
replacement color that is not loaded while the original one is has to be decided by a person.

The planning window and the queue always show what is wrong now. The push comes once per cause: SETTLE_S after it turned up,
for one the window showed already EARLY_S before the start, at night only if it cannot wait until the morning, and then
without a push.
"""
from __future__ import annotations

import json
import logging
import time

from . import archive, bambu, db, notices, printqueue, settings

log = logging.getLogger("planned")
EARLY_S = 3600
SETTLE_S = 10 * 60       # a spool being changed is no reason to call anybody
AGAIN_S = 3600           # put right for so long: the same cause can be told once more
EVERY_S = 10 * 60        # without any change in the AMS it is looked at so often (a spool was weighed, a print booked)
NIGHT = (22, 7)
KEY = "plancheck:"
# why it did not start: the short reason for the notice of planned.py
WHY = {"short": "Not enough filament", "color": "The loaded filament does not match the print file",
       "side": "The filament is in an AMS of the other nozzle", "prefer": "The replacement color is not loaded"}
_since: dict = {}        # key of a notice -> since when there is a reason for it
_gone: dict = {}         # key of a notice -> since when there is none any more
_last: dict = {"sig": None, "at": 0.0}


def _known(t) -> bool:
    return bool(t) and t.state.get("status") == "connected" and bool(getattr(t, "fresh", False)) and bool(bambu.job(t.snapshot())["state"])


def _running(pid: str, slots: list) -> dict:
    """{gid: grams} the running print still takes, in the terms of have_g."""
    from .api import ams
    jv = ams.job_view(pid)
    by, out = {s["name"]: s for s in slots}, {}
    for r in (jv or {}).get("rows") or [] if (jv or {}).get("active") else []:
        s = by.get(r["slot"])
        if s and s.get("have_g") is not None and r["have_g"] is not None:
            out[s["gid"]] = s["have_g"] - (r["have_g"] - r["need_g"])
    return out


def problems(pid: str, rows: list) -> dict:
    """{entry id: what stands in its way, None: nothing} for entries of the queue on this printer, in the order they print.
    Empty as long as nobody knows what is in the printer. One without a time would print now."""
    from .api import printfiles, queue
    from .live import printers
    t = printers.get(pid)
    if not rows or not _known(t):
        return {}
    snap, slots, out = t.snapshot(), printfiles.loaded(pid), {}
    refill = next((x["on"] for x in bambu.ams_settings(snap.get("print") or {}, bambu.model_name((bambu.get(pid) or {}).get("serial") or "")) if x["key"] == "refill"), True)
    used = _running(pid, slots)
    for e in rows:
        m = archive.meta(e["sha"]) or {}
        plate = next((x for x in m.get("plates") or [] if x["plate"] == e["plate"]), None)
        if not plate:
            continue
        mine = dict(used)
        if not printqueue._noz_fits(m.get("nozzles"), bambu.nozzle_sizes(snap)):
            out[e["id"]] = {"code": "nozzle", "size": " / ".join(sorted({f"{n:g}" for n in m["nozzles"] if n}))}
        else:
            out[e["id"]] = _filament(plate.get("filaments") or [], *queue.sided(e, pid, slots), e.get("prefer") or {}, mine, refill)
        if e["start_at"] and not out[e["id"]]:      # one that does not start uses nothing
            used = mine
    return out


def _filament(fils: list, slots: list, sides: dict, prefer: dict, used: dict, refill: bool):
    """The problem with the filament or None. used: grams of each slot taken before, this print's are added."""
    pick = archive.auto_pick(fils, slots, prefer, sides)
    if pick is None:
        return {"code": "side" if sides and archive.auto_pick(fils, slots, prefer) is not None else "color"}
    fits = lambda fe: [s for s in slots if not sides.get(fe["id"]) or not s.get("side") or s["side"] == sides[fe["id"]]]
    away = [fe for fe in fils if prefer.get(str(fe["id"])) and not _loaded(prefer[str(fe["id"])], fits(fe), pick[fe["id"]])]
    if away:        # to choose from: what no other color of the file prints from
        rest = lambda fe: [s for s in fits(fe) if s.get("product_id") and archive._same_type(fe["type"], s["type"]) and s["gid"] not in {pick[o["id"]] for o in fils if o is not fe}]
        return {"code": "prefer", "ids": [fe["id"] for fe in away], "products": [prefer[str(fe["id"])] for fe in away],
                "choose": {fe["id"]: list(dict.fromkeys(s["product_id"] for s in rest(fe))) for fe in away}}
    by, low = {s["gid"]: s for s in slots}, []
    for g in dict.fromkeys(pick.values()):       # several filaments can print from one slot
        on = [fe for fe in fils if pick[fe["id"]] == g]
        s, need = by[g], sum(fe.get("grams") or 0 for fe in on)
        pool = [s] + [by[o] for o in s.get("same") or [] if by[o].get("side") == s.get("side")] if refill else [s]
        if not need or any(x.get("have_g") is None for x in pool):       # nobody knows how much there is
            continue
        have = max(0, round(sum(x["have_g"] - used.get(x["gid"], 0) for x in pool)))
        if have + (s.get("slack") or 0) < need:
            low.append({"id": on[0]["id"], "need": round(need), "have": have, "product": s.get("product_id"), "label": s["label"] or s["type"]})
        used[g] = used.get(g, 0) + need
    return {"code": "short", "low": low} if low else None


def _loaded(product: int, slots: list, gid: int) -> bool:
    """This product is in one of the slots, or it prints from one (gid) with something nobody named that looks the same."""
    if any(s.get("product_id") == product for s in slots):
        return True
    with db.session() as conn:
        p = conn.execute("SELECT p.hex, l.name AS line FROM products p JOIN lines l ON l.id = p.line_id WHERE p.id = ?", (product,)).fetchone()
    return bool(p) and any(s["gid"] == gid and not s.get("product_id") and archive._same_type(p["line"], s["type"]) and archive.de00(p["hex"], s["color"]) <= archive.SAME_COLOR for s in slots)


def all_problems(rows: list) -> dict:
    """The same for the whole queue: every planned entry, and those that did not start at their time because of it."""
    out = {}
    for pid in {e["printer"] for e in rows if e["printer"]}:
        mine = [e for e in rows if e["printer"] == pid]
        out.update(problems(pid, sorted((e for e in mine if e["start_at"]), key=lambda e: (e["start_at"], e["id"]))))
        for e in mine:
            if stuck(e):
                out.update(problems(pid, [e]))
    return out


def stuck(e: dict) -> bool:
    """It did not start at its time because of its filament, and nobody has done anything about it yet."""
    return not e["start_at"] and bool((e.get("hold") or {}).get("stuck"))


def at(e: dict, pid: str, when: float):
    """For the planning window: the problem this entry would have on this printer at this time."""
    with db.session() as conn:
        rows = [r for r in printqueue.planned(conn) if r["printer"] == pid and r["id"] != e["id"] and r["start_at"] <= when]
    return problems(pid, rows + [{**e, "printer": pid, "start_at": when}]).get(e["id"])


def _cause(p: dict) -> str:
    return p["code"] + "".join(f".{x}" for x in p.get("ids") or [x["id"] for x in p.get("low") or []])


def shown(qid: int) -> None:
    """It was just planned (or its colors chosen): what is wrong now was on the screen, no push for that right away."""
    with db.session() as conn:
        rows = printqueue.rows(conn)
    e = next((r for r in rows if r["id"] == qid and r["start_at"]), None)
    p = all_problems(rows).get(qid) if e else None
    if e:
        with db.session(write=True) as conn:
            waits = {k: v for k, v in (e.get("hold") or {}).items() if k == "module"}       # it goes on waiting (planned.waits)
            printqueue.set_hold(conn, e, {**waits, "at": time.time(), "why": [_cause(p)] if p else []})


def night(t: float) -> bool:
    h = time.localtime(t).tm_hour
    return h >= NIGHT[0] or h < NIGHT[1]


def _clock(t: float, hour: int, day: int = 0) -> float:
    lt = time.localtime(t)
    return time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday + day, hour, 0, 0, 0, 0, -1))


def by_day(t: float) -> float:
    """This time, or 21:00 before it when it is at night: nothing is pushed then."""
    return _clock(t, NIGHT[0] - 1, -1 if time.localtime(t).tm_hour < NIGHT[1] else 0) if night(t) else t


def _due(e: dict, cause: str, first: float, now: float):
    """Is it time to tell? None: not yet, True: with a push, False: only in the bell."""
    was, start = e.get("hold") or {}, e["start_at"]
    if cause in (was.get("why") or []):
        when = start - EARLY_S
        when = by_day(when) if by_day(when) > was["at"] else when      # the evening before, unless it was planned later than that
        if when <= was["at"]:       # planned at short notice: it was on the screen just now
            return None
    else:
        when = first + SETTLE_S
    if now < when:
        return None
    if not night(now):
        return True
    morning = _clock(now, NIGHT[1], 1 if time.localtime(now).tm_hour >= NIGHT[0] else 0)
    return None if morning < start else False


def _text(e: dict, p: dict) -> tuple:
    from . import planned
    name = planned._name(e)
    if p["code"] == "short":
        x = p["low"][0]
        return "Not enough filament for the planned print: {0}. {1}: {2} g needed, {3} g there.", [name, _product(x["product"]) or x["label"], x["need"], x["have"]]
    if p["code"] == "prefer":
        return "Replacement color for the planned print not loaded: {0}. {1} is missing, the original color is there. Please choose.", [name, _product(p["products"][0]) or "?"]
    if p["code"] == "side":
        return "Filament for the planned print at the wrong nozzle: {0}. Put it into the other AMS.", [name]
    if p["code"] == "nozzle":
        return "Nozzle for the planned print does not fit: {0}. It was sliced for {1} mm.", [name, p["size"]]
    return "Filament for the planned print not loaded: {0}", [name]


def _product(pid) -> str:
    with db.session() as conn:
        r = conn.execute("SELECT p.color_name, p.name_en, p.name_de, l.name AS line FROM products p JOIN lines l ON l.id = p.line_id WHERE p.id = ?", (pid,)).fetchone()
    return f"{r['line']} {(r['name_de'] if settings.lang() == 'de' else r['name_en']) or r['color_name'] or ''}".strip() if r else ""


def _signature(rows: list) -> str:
    from .live import printers
    out = [[e["id"], e["printer"], e["start_at"], e["prefer"]] for e in rows]
    for pid in sorted({e["printer"] for e in rows}):
        t = printers.get(pid)
        out.append([pid, _known(t), [[x.get(k) for k in ("name", "type", "color", "tray_uuid", "remain")] for x in t.state.get("trays") or []] if t else []])
    return json.dumps(out, default=str)


def look(rows: list, now: float) -> bool:
    """Every 15 seconds with the planned entries: looks closer when something changed in the AMS or in the plans, else now
    and then. True when the bell has something new, or something less."""
    rows = [e for e in rows if e["start_at"] > now]
    sig = _signature(rows)
    waits = any(now >= s + SETTLE_S > _last["at"] for s in _since.values())
    if sig == _last["sig"] and 0 <= now - _last["at"] < EVERY_S and not waits:
        return False
    _last.update(sig=sig, at=now)
    got, told, keep, unknown = all_problems(rows), False, set(), []
    for e in rows:
        start = f"{KEY}{e['id']}:{int(e['start_at'])}:"
        if e["id"] not in got:
            unknown.append(start)
            continue
        p = got[e["id"]]
        if not p:
            continue
        cause = _cause(p)
        key = start + cause
        keep.add(key)
        push = _due(e, cause, _since.setdefault(key, now), now)
        if push is not None:
            title, args = _text(e, p)
            told |= notices.add("job", key, title, args, "warn", "queue:", push_too=push, printer=e["printer"])
    there = lambda k: k in keep or any(k.startswith(u) for u in unknown)
    for k in [k for k in _since if not there(k)]:
        del _since[k]
    return _clear(there, now) or told


def _clear(there, now: float) -> bool:
    """Put right, started or taken out: the notice goes by itself."""
    with db.session() as conn:
        rows = conn.execute("SELECT key, hidden FROM notices WHERE key LIKE ?", (KEY + "%",)).fetchall()
    new = False
    for r in rows:
        if there(r["key"]):
            _gone.pop(r["key"], None)
            continue
        if not r["hidden"]:
            notices.hide_key(r["key"])
            new = True
        if now - _gone.setdefault(r["key"], now) > AGAIN_S:
            del _gone[r["key"]]
            with db.session(write=True) as conn:
                conn.execute("DELETE FROM notices WHERE key = ?", (r["key"],))
    return new
