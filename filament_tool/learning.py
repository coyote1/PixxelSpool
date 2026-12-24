"""What PixxelSpool learns from weighing.

- Consumption: a spool weighed twice lost so many grams, and the print files of the prints in between say how many it should
  have been. From several such stretches comes a factor for its filament line (stats.yield_of): prints are counted off with
  it, and "is it enough" reckons with it. Only stretches where every print is known count.
- The scale itself: what an empty spool weighs is known. Several of them always a bit off in the same direction means that
  the scale is off, or, with the spools of one line only, that the weight of its empty spool is wrong. PixxelSpool says so
  and leaves the change to the user.
"""
from __future__ import annotations

import json
import sqlite3
import time
from datetime import datetime, timedelta
from typing import Optional

DROP_G = 150        # a stretch is at least this long: a weight is a few grams off each time
OFF = 0.1           # further off than this, a print is missing or was made with something else: not used
NEED_G = 600        # so many grams, in ...
NEED_N = 3          # ... so many stretches, before a line gets its factor
KEEP = 80           # weights kept per spool
SAME_G = 20         # weighed again and again (a scale the spool stays on): one weight per step of this size is enough
DAYS = 120          # spools not weighed for this long are not looked at again
FAILED = 0.1        # the amount of a failed print or one with skipped objects is only an estimate: at most this share of a stretch

EMPTIES = 10        # empty spools remembered per scale
EMPTY_N = 3         # so many before it says something
EMPTY_G = 5         # off by this much
EMPTY_MAX_G = 60    # further off: something else hung there

_FMT = "%Y-%m-%d %H:%M:%S"


# ---------------------------------------------------------------- consumption

def note(conn: sqlite3.Connection, spool_id: int, g: float, src: str) -> None:
    """A spool was weighed: g with its empty spool, to the gram. src: with what ("hand", or the scale and when it was
    set up): only weights of the same scale are compared."""
    last = conn.execute("SELECT id, g, src FROM weighings WHERE spool_id = ? ORDER BY id DESC LIMIT 2", (spool_id,)).fetchall()
    if len(last) == 2 and {r["src"] for r in last} == {src} and max(abs(r["g"] - g) for r in last) < SAME_G and abs(last[0]["g"] - last[1]["g"]) < SAME_G:
        conn.execute("DELETE FROM weighings WHERE id = ?", (last[0]["id"],))
    conn.execute("INSERT INTO weighings (spool_id, g, src) VALUES (?, ?, ?)", (spool_id, round(float(g), 1), src))
    conn.execute("DELETE FROM weighings WHERE spool_id = ? AND id NOT IN (SELECT id FROM weighings WHERE spool_id = ? ORDER BY id DESC LIMIT ?)", (spool_id, spool_id, KEEP))
    refresh(conn, spool_id)


def weighed(r) -> bool:
    """The amounts of this print were weighed: the page asks for that when a print failed or objects were skipped. Real
    grams, not those of a print file. (Entered by hand for a print that was finished, they come from the slicer.)"""
    return r["note"] == "hand" and (r["state"] != "finish" or bool(r["skipped"]))


def _prints(conn: sqlite3.Connection, ids: set, since: str) -> tuple:
    """({spool: [(start, end, grams, failed, the spool was weighed during it, its amounts were weighed)]}, when prints without amounts ran [(start, end)])."""
    by: dict = {}
    unknown = []
    for r in conn.execute("SELECT ts, state, note, minutes, skipped, detail FROM prints WHERE ts >= ?", (since,)):
        try:
            start = (datetime.strptime(r["ts"], _FMT) - timedelta(minutes=float(r["minutes"] or 0))).strftime(_FMT)
            rows = json.loads(r["detail"] or "[]")
        except (ValueError, TypeError):
            continue
        if r["note"] == "file":
            unknown.append((start, r["ts"]))
        for d in rows if isinstance(rows, list) else []:
            if isinstance(d, dict) and d.get("spool_id") in ids:
                by.setdefault(d["spool_id"], []).append((start, r["ts"], float(d.get("grams") or 0), r["state"] != "finish" or bool(r["skipped"]), "due" in d, weighed(r)))
    return by, unknown


def _stretch(a, b, times: list, prints: list, unknown: list) -> Optional[tuple]:
    """(grams by the print files, grams weighed by hand) between two weights a and b, None when that is not known for sure.
    times: all its weights."""
    if any(s < b and e > a for s, e in unknown):
        return None
    got = failed = real = 0.0
    for start, end, grams, bad, during, scaled in prints:
        if during:      # it was weighed while this one ran: before the last weight in it (it may have paused, so longer than announced)
            at = max((t for t in times if t < end), default="")
            if at in (a, b):
                return None
            start = min(start, at or start)
        if end <= a or start >= b:
            continue
        if start < a or end > b:
            return None
        if scaled:
            real += grams
            continue
        got += grams
        failed += grams if bad else 0
    return None if got <= 0 or failed > got * FAILED else (got, real)


def _stretches(weights: list, prints: list, unknown: list) -> list:
    """[[factor, grams]] of one spool. weights: [(ts, g, src)] in their order."""
    out = []
    for src in {w[2] for w in weights}:
        base = None
        mine = [w for w in weights if w[2] == src]
        for w in mine:
            if base is None or w[1] > base[1] + 10:       # heavier than before: a wrong weight, or filament was wound on
                base = w
            elif base[1] - w[1] >= DROP_G:
                got = _stretch(base[0], w[0], [x[0] for x in weights], prints, unknown)
                lost = base[1] - w[1] - (got[1] if got else 0)      # what was weighed by hand says nothing about the print files
                if got and lost >= DROP_G and abs(got[0] / lost - 1) <= OFF:
                    out.append([round(got[0] / lost, 4), round(lost)])
                base = w
    return out


def refresh(conn: sqlite3.Connection, spool_id: Optional[int] = None) -> None:
    """Work out the stretches again: of this spool, or of all weighed lately (a print came in or was corrected)."""
    since = (datetime.now() - timedelta(days=DAYS)).strftime(_FMT)
    by: dict = {}
    for r in conn.execute("SELECT spool_id, ts, g, src FROM weighings WHERE spool_id IN (SELECT spool_id FROM weighings WHERE ts >= ? AND (? IS NULL OR spool_id = ?) "
                          "GROUP BY spool_id HAVING COUNT(*) > 1) OR spool_id = ? ORDER BY id", (since, spool_id, spool_id, spool_id)):
        by.setdefault(r["spool_id"], []).append((r["ts"], r["g"], r["src"]))
    if not by:
        return
    prints, unknown = _prints(conn, set(by), min(w[0][0] for w in by.values()))
    running = {s.get("spool_id") for r in conn.execute("SELECT data FROM seats") for segs in _json(r["data"]).values() for s in segs}
    for sid, weights in by.items():
        if sid in running:      # what it printed since is not recorded yet
            continue
        got = _stretches(weights, prints.get(sid, []), unknown)
        if got:
            conn.execute("INSERT OR REPLACE INTO yields (spool_id, data) VALUES (?, ?)", (sid, json.dumps(got)))
        else:
            conn.execute("DELETE FROM yields WHERE spool_id = ?", (sid,))


def _json(text) -> dict:
    try:
        d = json.loads(text or "{}")
        return d if isinstance(d, dict) else {}
    except ValueError:
        return {}


def stretches(conn: sqlite3.Connection, line_id) -> list:
    """[(factor, grams)] of the spools of this line, the newest spools first."""
    out: list = []
    for r in conn.execute("SELECT y.data FROM yields y JOIN spools s ON s.id = y.spool_id JOIN products p ON p.id = s.product_id "
                          "WHERE p.line_id = ? ORDER BY y.spool_id DESC LIMIT 20", (line_id,)):
        out += [tuple(x) for x in json.loads(r["data"])]
    return out[:40]


def middle(got: list) -> float:
    """The factor in the middle of [(factor, grams)], each counting as much as its grams."""
    got, half, n = sorted(got), sum(g for _, g in got) / 2, 0.0
    for i, (f, g) in enumerate(got):
        n += g
        if abs(n - half) < 1e-6 and i + 1 < len(got):
            return (f + got[i + 1][0]) / 2
        if n > half:
            return f
    return got[-1][0]


def overview(conn: sqlite3.Connection) -> list:
    """What is known per line, for the pages: {line, brand, factor (None: not enough yet), grams, need}."""
    from . import stats
    out = []
    for r in conn.execute("SELECT DISTINCT l.id, l.name, l.brand FROM lines l JOIN products p ON p.line_id = l.id JOIN spools s ON s.product_id = p.id "
                          "WHERE s.id IN (SELECT spool_id FROM yields) OR s.ran_g IS NOT NULL AND s.status = 'empty' ORDER BY l.name"):
        got, enough = stats.known_yields(conn, r["id"])
        if got:
            out.append({"line": r["name"], "brand": r["brand"] or "", "factor": round(middle(got), 3) if enough else None,
                        "grams": round(sum(g for _, g in got)), "count": len(got)})
    return sorted(out, key=lambda x: (x["factor"] is None, -x["grams"]))


# ---------------------------------------------------------------- the scale against empty spools

def empty_sample(sp: dict, grams: float, tare: float) -> Optional[dict]:
    """An empty spool as this scale shows it. None when that says nothing: its empty spool was never entered, or there may be
    something left on it."""
    if sp.get("brand") and sp.get("spool_g") is None:
        return None
    off = grams - tare
    if abs(off) > EMPTY_MAX_G:
        return None
    if off > 0 and not sp.get("ran_out"):       # taken off with a rest on it: up to 10 g are normal
        if off > 10:
            return None
        off = 0
    return {"spool": sp["id"], "line": sp["line_id"] if sp.get("brand") else 0, "off": round(off, 1), "tare": tare, "at": int(time.time())}


def _median(v: list) -> float:
    v = sorted(v)
    n = len(v)
    return (v[(n - 1) // 2] + v[n // 2]) / 2


def verdict(samples: list) -> dict:
    """{"n", "state": "few"|"ok"|"off"|"line", "off": grams, "line": id}. "off": the scale is; "line": only the empty spools of
    this one line are, so its weight is wrong in the data."""
    groups: dict = {}
    for s in samples or []:
        groups.setdefault(s["line"], []).append(s["off"])
    n = sum(len(v) for v in groups.values())
    out = {"n": n, "need": EMPTY_N, "state": "few", "off": None}
    if n < EMPTY_N:
        return out
    mid = {k: _median(v) for k, v in groups.items()}
    bad = {k: m for k, m in mid.items() if abs(m) >= EMPTY_G}
    every = _median([x for v in groups.values() for x in v])
    same = len({m > 0 for m in bad.values()}) == 1
    if 0 in bad and len(groups[0]) >= EMPTY_N or len(bad) >= 2 and len(bad) == len(mid) and same:
        return {**out, "state": "off", "off": round(mid[0] if 0 in bad else every)}
    line = next((k for k in bad if k and len(groups[k]) >= EMPTY_N), None)
    if line:
        return {**out, "state": "line", "line": line, "off": round(bad[line])}
    return {**out, "state": "few" if bad else "ok", "off": round(every)}
