"""Print queue: sliced print files (from the print archive) waiting for a printer, worked through from the top.

An entry names an archived file, its plate, how many copies, a printer (or none: the next free printer of the model the
file was sliced for, with the nozzle it was sliced for) and the replacement colors chosen for it. Nothing here starts a
print: a free printer only says what comes next; the print is started by hand once the build plate is empty
("Print again" dialog), which then counts the copy as done. An entry with a time (start_at) is kept out of that order: it
starts by itself (planned.py). clear: what its printer had printed last when the user said the build plate is empty, null: not said.
dry_h: the AMS dries its filament so many hours before (planned.py), dry_st: what came of it ({at, hours, units} or {no: why}).
hold: what planned_check.py remembers: while planned {at, why: what the user saw when planning it}, {stuck: true} once its time
went by because of its filament.
"""
from __future__ import annotations

import json
import sqlite3
import time
from typing import Optional

from . import archive, bambu

TABLE = """CREATE TABLE IF NOT EXISTS queue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pos REAL NOT NULL,
    sha TEXT NOT NULL,
    plate INTEGER NOT NULL DEFAULT 1,
    printer TEXT,
    copies INTEGER NOT NULL DEFAULT 1,
    done INTEGER NOT NULL DEFAULT 0,
    prefer TEXT NOT NULL DEFAULT '{}',
    added TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    start_at REAL,
    clear TEXT,
    dry_h INTEGER,
    dry_st TEXT,
    seen REAL,
    hold TEXT
)"""
# a print on its way to its printer (planned.py): what comes of it is not known yet, and the time of a planned one is used up.
# Kept here so that a restart in this moment does not lose it without a word, and nothing else starts there meanwhile.
# data: {e: the planned entry, None: started by hand, sent: see planned.sending}
TRY = "CREATE TABLE IF NOT EXISTS queue_try (printer TEXT PRIMARY KEY, data TEXT NOT NULL)"
PLAN_DAYS = 14           # so far ahead a print can be planned
MAX_ENTRIES, MAX_COPIES = 200, 99


def ensure(conn: sqlite3.Connection) -> None:
    """The table, also in a database restored from a backup made before the queue existed."""
    conn.execute(TABLE)
    conn.execute(TRY)
    there = {r[1] for r in conn.execute("PRAGMA table_info(queue)")}
    for col, kind in (("start_at", "REAL"), ("clear", "TEXT"), ("dry_h", "INTEGER"), ("dry_st", "TEXT"), ("seen", "REAL"), ("hold", "TEXT")):
        if col not in there:
            try:
                conn.execute(f"ALTER TABLE queue ADD COLUMN {col} {kind}")
            except sqlite3.OperationalError as e:       # another thread was faster
                if "duplicate column" not in str(e):
                    raise


def _norm(model) -> str:
    return str(model or "").lower().replace("bambu lab", "").strip()


def fits(file_model, printer_model) -> bool:
    """Sliced for this printer model (a model unknown on either side is allowed, as for "Print again")."""
    a, b = _norm(file_model), _norm(printer_model)
    return not a or not b or a == b


def _noz_fits(file_noz, printer_noz) -> bool:
    a, b = [n for n in file_noz or [] if n], [n for n in printer_noz or [] if n]
    return not a or not b or all(any(abs(x - y) < 0.01 for y in b) for x in a)


def entry(r) -> dict:
    d = dict(r)
    try:
        d["prefer"] = {str(k): int(v) for k, v in json.loads(d["prefer"] or "{}").items()}
    except (TypeError, ValueError, AttributeError):
        d["prefer"] = {}
    try:
        st = json.loads(d["dry_st"] or "null")
    except (TypeError, ValueError):     # one damaged entry must not hold up the whole queue
        st = None
    try:
        hold = json.loads(d.get("hold") or "null")
    except (TypeError, ValueError):
        hold = None
    d["hold"] = hold if isinstance(hold, dict) else None
    d["dry_st"] = st if isinstance(st, dict) and ("no" in st or {"at", "hours", "units"} <= set(st)) else None
    return d


def rows(conn: sqlite3.Connection) -> list:
    ensure(conn)
    return [entry(r) for r in conn.execute("SELECT * FROM queue ORDER BY pos, id")]


def shas(conn: sqlite3.Connection) -> set:
    ensure(conn)
    return {r[0] for r in conn.execute("SELECT DISTINCT sha FROM queue")}


def _clean_prefer(v) -> str:
    if not isinstance(v, dict):
        return "{}"
    out = {}
    for k, p in list(v.items())[:64]:
        try:
            if str(k).isdigit() and int(p) > 0:
                out[str(int(k))] = int(p)
        except (TypeError, ValueError):
            pass
    return json.dumps(out)


def _copies(v) -> int:
    try:
        return max(1, min(MAX_COPIES, int(v)))
    except (TypeError, ValueError):
        raise ValueError("Invalid request")


def add(conn: sqlite3.Connection, sha: str, plate, printer: Optional[str], copies=1, prefer=None) -> int:
    ensure(conn)
    m = archive.meta(sha)
    if not m:
        raise ValueError("The print file is no longer in the archive")
    plates = [p["plate"] for p in m.get("plates") or []]
    try:
        plate = int(plate) if plate not in (None, "") else (plates[0] if plates else 1)
    except (TypeError, ValueError):
        raise ValueError("Invalid request")
    if plate not in plates:
        raise ValueError("This plate is not in the print file")
    if conn.execute("SELECT COUNT(*) FROM queue").fetchone()[0] >= MAX_ENTRIES:
        raise ValueError("The queue is full")
    pos = (conn.execute("SELECT MAX(pos) FROM queue").fetchone()[0] or 0) + 1
    cur = conn.execute("INSERT INTO queue (pos, sha, plate, printer, copies, prefer) VALUES (?, ?, ?, ?, ?, ?)",
                       (pos, sha, plate, str(printer)[:64] if printer else None, _copies(copies), _clean_prefer(prefer)))
    return cur.lastrowid


def add_plates(conn: sqlite3.Connection, sha: str, plates, printer: Optional[str], copies=1, prefer=None) -> list:
    """Several plates of a file at once (None: all of them): an entry for each, in the order of the file."""
    m = archive.meta(sha)
    if not m:
        raise ValueError("The print file is no longer in the archive")
    have = [p["plate"] for p in m.get("plates") or []]
    if plates is None:
        plates = have or [None]
    elif not isinstance(plates, list) or not plates or not all(type(x) is int for x in plates):
        raise ValueError("Invalid request")
    elif set(plates) - set(have):
        raise ValueError("This plate is not in the print file")
    else:
        plates = [x for x in have if x in plates]
    return [add(conn, sha, x, printer, copies, prefer) for x in plates]


def change(conn: sqlite3.Connection, qid: int, payload: dict) -> None:
    ensure(conn)
    r = conn.execute("SELECT * FROM queue WHERE id = ?", (qid,)).fetchone()
    if not r:
        raise ValueError("No longer in the queue")
    if "printer" in payload:
        p = payload["printer"]
        p = str(p)[:64] if p else None
        conn.execute("UPDATE queue SET printer = ?, start_at = CASE WHEN printer IS ? THEN start_at END, clear = CASE WHEN printer IS ? THEN clear END, "
                     "dry_h = CASE WHEN printer IS ? THEN dry_h END, dry_st = CASE WHEN printer IS ? THEN dry_st END, "
                     "hold = CASE WHEN printer IS ? THEN hold END WHERE id = ?", (p, p, p, p, p, p, qid))
    if "copies" in payload:
        conn.execute("UPDATE queue SET copies = ? WHERE id = ?", (max(_copies(payload["copies"]), r["done"] + 1), qid))
    if "prefer" in payload:
        conn.execute("UPDATE queue SET prefer = ? WHERE id = ?", (_clean_prefer(payload["prefer"]), qid))


def plan_at(conn: sqlite3.Connection, qid: int, at, printer: str, clear: Optional[str], dry=None) -> None:
    """Start this entry by itself at this time (seconds since 1970) on this printer. clear, dry (hours): see above."""
    ensure(conn)
    try:
        at = float(at)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("Invalid request")
    if not time.time() < at <= time.time() + PLAN_DAYS * 86400:       # also false for NaN
        raise ValueError("Choose a time in the next two weeks")
    if dry is not None and (type(dry) is not int or not 1 <= dry <= 24):
        raise ValueError("Please enter 1 to 24 hours")
    if not conn.execute("UPDATE queue SET start_at = ?, clear = ?, printer = ?, dry_h = ?, dry_st = NULL, hold = NULL, seen = ? WHERE id = ?", (at, clear, printer, dry, time.time(), qid)).rowcount:
        raise ValueError("No longer in the queue")


def unplan(conn: sqlite3.Connection, qid: int, at=None, stuck: bool = False) -> bool:
    """No time any more. at: only if it still is this one. stuck: it went by because of the filament."""
    ensure(conn)
    return conn.execute("UPDATE queue SET start_at = NULL, clear = NULL, dry_h = NULL, dry_st = NULL, hold = ? WHERE id = ? AND start_at IS NOT NULL AND (? IS NULL OR start_at = ?)",
                        ('{"stuck": true}' if stuck else None, qid, at, at)).rowcount > 0


def set_clear(conn: sqlite3.Connection, qid: int, clear: str) -> None:
    ensure(conn)
    conn.execute("UPDATE queue SET clear = ?, seen = ? WHERE id = ? AND start_at IS NOT NULL", (clear, time.time(), qid))


def set_dry(conn: sqlite3.Connection, e: dict, st: dict) -> bool:
    """What came of the drying before this planned print, unless it was planned anew (or removed) meanwhile: False then."""
    return conn.execute("UPDATE queue SET dry_st = ? WHERE id = ? AND start_at = ? AND dry_h = ?", (json.dumps(st), e["id"], e["start_at"], e["dry_h"])).rowcount > 0


def set_hold(conn: sqlite3.Connection, e: dict, hold: dict) -> None:
    conn.execute("UPDATE queue SET hold = ? WHERE id = ? AND start_at = ?", (json.dumps(hold), e["id"], e["start_at"]))


def set_try(conn: sqlite3.Connection, printer: str, data: Optional[dict]) -> None:
    """The print on its way to this printer, None: it is known what came of it."""
    ensure(conn)
    if data is None:
        conn.execute("DELETE FROM queue_try WHERE printer = ?", (printer,))
    else:
        conn.execute("INSERT OR REPLACE INTO queue_try (printer, data) VALUES (?, ?)", (printer, json.dumps(data)))


def tries(conn: sqlite3.Connection) -> dict:
    ensure(conn)
    return {r["printer"]: json.loads(r["data"]) for r in conn.execute("SELECT * FROM queue_try")}


def unclear(conn: sqlite3.Connection, printer: str) -> None:
    """Something prints on this printer: nobody knows any more that its build plate is empty."""
    conn.execute("UPDATE queue SET clear = NULL WHERE printer = ?", (printer,))


def watched(conn: sqlite3.Connection, printer: str, now: float) -> None:
    """The printer was in view until now, nothing was printed on it since the build plate was said to be empty."""
    conn.execute("UPDATE queue SET seen = ? WHERE printer = ? AND clear IS NOT NULL", (now, printer))


def printer_gone(conn: sqlite3.Connection, printer: str) -> None:
    ensure(conn)
    conn.execute("UPDATE queue SET printer = NULL, start_at = NULL, clear = NULL, dry_h = NULL, dry_st = NULL, hold = NULL WHERE printer = ?", (printer,))
    set_try(conn, printer, None)


def planned(conn: sqlite3.Connection) -> list:
    ensure(conn)
    return [entry(r) for r in conn.execute("SELECT * FROM queue WHERE start_at IS NOT NULL ORDER BY start_at, id")]


def order(conn: sqlite3.Connection, ids: list) -> None:
    """The entries in this order (ids not named keep their place after them)."""
    ensure(conn)
    have = [r["id"] for r in conn.execute("SELECT id FROM queue ORDER BY pos, id")]
    want = []
    for i in ids if isinstance(ids, list) else []:
        try:
            i = int(i)
        except (TypeError, ValueError):
            continue
        if i in have and i not in want:
            want.append(i)
    for n, i in enumerate(want + [i for i in have if i not in want], 1):
        conn.execute("UPDATE queue SET pos = ? WHERE id = ?", (n, i))


def remove(conn: sqlite3.Connection, qid: int) -> None:
    ensure(conn)
    conn.execute("DELETE FROM queue WHERE id = ?", (qid,))
    for pid, d in tries(conn).items():      # removed while its print starts: a restart does not bring it back either
        if ((d.get("sent") or {}).get("row") or {}).get("id") == qid:
            set_try(conn, pid, {**d, "sent": {**d["sent"], "row": None}})


def started(conn: sqlite3.Connection, qid, sha: str, plate: int, printer: str = "") -> Optional[dict]:
    """A copy of this entry went to a printer: counted; the last one takes the entry out of the queue. Only when the
    file and plate printed are the entry's (an id from the page may be old or name another file). Returns the entry as it was (for back), None if not counted.
    One planned for later keeps its time for the other copies; on this printer its build plate is no longer empty then, and it dries anew."""
    ensure(conn)
    try:
        qid = int(qid)
    except (TypeError, ValueError):
        return None
    row = conn.execute("SELECT * FROM queue WHERE id = ? AND sha = ? AND plate = ?", (qid, sha, int(plate))).fetchone()
    if not row:
        return None
    conn.execute("UPDATE queue SET done = done + 1, clear = CASE WHEN printer IS NOT ? THEN clear END, dry_st = CASE WHEN printer IS NOT ? THEN dry_st END, "
                 "hold = CASE WHEN start_at IS NOT NULL THEN hold END WHERE id = ?", (printer, printer, qid))
    conn.execute("DELETE FROM queue WHERE id = ? AND done >= copies", (qid,))
    return dict(row)


def back(conn: sqlite3.Connection, row: dict) -> None:
    """The copy counted last (started) was never printed: the start failed before the first layer. It waits again."""
    ensure(conn)
    if conn.execute("UPDATE queue SET done = MAX(done - 1, 0) WHERE id = ? AND sha = ?", (row["id"], row["sha"])).rowcount:
        return
    row = {**row, "done": max(row["copies"] - 1, 0), "start_at": None, "clear": None, "dry_h": None, "dry_st": None, "hold": None}       # it was gone because every copy counted: just this one waits again
    cols = list(row)
    conn.execute(f"INSERT OR IGNORE INTO queue ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", [row[c] for c in cols])


def unsent(conn: sqlite3.Connection, row: dict) -> None:
    """The start command was refused or did not go out: the copy waits again, one planned for later with its time and what
    it waits for (its build plate has to be confirmed again)."""
    back(conn, row)
    if row["start_at"]:
        conn.execute("UPDATE queue SET start_at = ?, dry_h = ?, dry_st = ?, hold = ? WHERE id = ?", (row["start_at"], row["dry_h"], row["dry_st"], row["hold"], row["id"]))


def plan(entries: list, printers: list) -> dict:
    """When each entry prints and where. printers: [{id, name, model, nozzles: [diameter], online, state, left_min,
    pending, known, module}] (left_min: minutes until the running print ends; pending: a print was just started there and the
    printer has not taken it up yet; known: its state is known since it (re)connected; module: its laser or cutting module is on the toolhead). Every copy goes to the fitting
    printer free first (or its fixed printer); an entry whose file is gone, or with no fitting printer, waits without
    holding anything up. Returns {"entries": {id: {...}}, "printers": {id: {...}}}."""
    free, nxt, busy = {}, {}, {p["id"]: p.get("state") in bambu.BUSY or bool(p.get("pending")) for p in printers}
    for p in printers:
        free[p["id"]] = max(0.0, float(p.get("left_min") or 0)) if busy[p["id"]] and p.get("online") else 0.0
    idle = dict(free)        # when each printer is done with what it prints now
    out = {}
    for e in entries:
        m = e.get("meta")
        info = {"fits": [], "start_in": None, "end_in": None, "printer_now": None, "why": ""}
        out[e["id"]] = info
        if not m:
            info["why"] = "The print file is no longer in the archive"
            continue
        pl = next((x for x in m.get("plates") or [] if x["plate"] == e["plate"]), None)
        if pl is None and m.get("plates"):
            info["why"] = "This plate is not in the print file"
            continue
        minutes = float((pl or {}).get("minutes") or 0)
        same = [p for p in printers if fits(m.get("model"), p.get("model"))]
        cand = [p for p in same if _noz_fits(m.get("nozzles"), p.get("nozzles"))]
        info["fits"] = [p["id"] for p in cand]

        def unfit(p=None):      # why no printer (or this one) fits: the model, else the nozzle the file was sliced for
            if (p is None and not same) or (p is not None and p not in same):
                name = str(m.get("model") or "").replace("Bambu Lab", "").strip()
                if name:
                    info["why"], info["why_args"] = "Sliced for {0}", [name]
                else:
                    info["why"] = "Sliced for another printer model"
            else:
                noz = " / ".join(sorted({f"{n:g}" for n in m.get("nozzles") or [] if n}))
                info["why"], info["why_args"] = "Sliced for a {0} mm nozzle", [noz]
        if e.get("printer"):
            fixed = [p for p in printers if p["id"] == e["printer"]]
            if not fixed:
                info["why"] = "This printer is no longer set up"
                continue
            if fixed[0] not in cand:
                unfit(fixed[0])
                continue
            cand = fixed
        if not cand:
            unfit()
            continue
        online = [p for p in cand if p.get("online")]
        if not online:
            info["why"] = "No fitting printer is connected" if not e.get("printer") else "Printer is not connected"
            continue
        if m.get("model"):          # one of an unknown model takes it only when no printer of the right model is there
            online = [p for p in online if p.get("model")] or online
        if e.get("start_at"):       # starts by itself at its time (planned.py): it holds nothing up before
            p, start = online[0], max(0.0, (e["start_at"] - time.time()) / 60)
            info.update(start_in=round(start), end_in=round(start + minutes), printer_now=p["id"], late=idle[p["id"]] > start)
            continue
        for k in range(max(1, e["copies"] - e["done"])):
            p = min(online, key=lambda x: (free[x["id"]], busy[x["id"]], printers.index(x)))      # one that has just begun does not know its time yet
            start = free[p["id"]]
            free[p["id"]] = start + minutes
            nxt.setdefault(p["id"], e["id"])        # every copy: the second one is what comes next on another printer
            if k == 0:
                info.update(start_in=round(start), printer_now=p["id"])
            info["end_in"] = round(start + minutes)
    pout = {p["id"]: {"next": nxt.get(p["id"]), "free_in": round(free.get(p["id"], 0)) if p.get("online") else None,
                      "idle_in": round(idle.get(p["id"], 0)) if p.get("online") else None,
                      "busy": busy[p["id"]]} for p in printers}
    # the first entry of a printer that is free now can be started (after the plate is cleared); not while its state
    # is unknown (just reconnected, nothing reported yet)
    known, module = {p["id"]: p.get("known", True) for p in printers}, {p["id"] for p in printers if p.get("module")}
    for pid, v in pout.items():
        v["ready"] = bool(v["next"] is not None and not v["busy"] and known.get(pid) and pid not in module)
        if v["ready"] and out[v["next"]]["printer_now"] == pid:     # the entry names the printer of its first copy
            out[v["next"]]["ready"] = pid
    return {"entries": out, "printers": pout}
