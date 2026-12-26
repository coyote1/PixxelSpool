"""One message when the running print reaches a layer the user picked, to look whether a critical spot turns out well.

On its own on purpose: a thread that only reads what the printers last reported (BambuThread.snapshot) while such a wish is
set. Nothing that books, plans or starts a print calls it, so nothing that goes wrong here reaches them. One wish per
printer, kept in data/layer_notes.json over a restart. It belongs to one print and goes with it.
"""
from __future__ import annotations

import logging
import secrets
import threading
import time
from typing import Optional

from . import bambu, db, jobnames, jsonfile, live, logic, notices

log = logging.getLogger("layernote")
PATH = db.DATA_DIR / "layer_notes.json"
EVERY = 3               # seconds between two looks, only while a wish is set
SAVE_S = 60             # how far the print is, is stored at most this often
LATE_S = 60             # finished between two looks: still told when the print was seen running so shortly before
PRINTS = ("running", "pause")       # while it prepares, the layers may still be those of the print before
_lock = threading.Lock()
_wake = threading.Event()
_said: dict = {}         # printer id -> the last error in the log, not the same one every few seconds


def _load() -> dict:
    whole = lambda x: isinstance(x, int) and not isinstance(x, bool)
    return {pid: {**{k: n[k] for k in ("id", "layer", "task", "name", "seen")}, "no": None}
            for pid, n in jsonfile.load(PATH).items() if isinstance(n, dict) and whole(n.get("layer")) and whole(n.get("seen"))
            and all(isinstance(n.get(k), str) for k in ("id", "task", "name"))}


# printer id -> {"id", "layer": the one waited for, "task", "name": of the print, "seen": the layer it was at last,
# "no": BambuThread.print_no of the print, None after a restart, "run": when it was last seen running, "saved": when stored}
_notes: dict = _load()


def _store(notes: dict) -> None:
    jsonfile.save(PATH, {pid: {k: n[k] for k in ("id", "layer", "task", "name", "seen")} for pid, n in notes.items()})


def _put(pid: str, note: Optional[dict]) -> None:
    """Under _lock. Stored first: a disk that is full changes nothing."""
    global _notes
    new = {k: n for k, n in _notes.items() if k != pid}
    if note:
        new[pid] = {**note, "saved": time.monotonic()}
    _store(new)
    _notes = new            # in one step: the thread and the cards read it without the lock


def _same(n: dict, t, j: dict) -> bool:
    """Is this still the print the wish was set for? One started at the printer has the same task every time."""
    if bambu._other_print((n["task"], n["name"]), (j["task"] or j["name"], j["name"])):
        return False
    if not n["task"].startswith("local:"):
        return True
    if n["no"] is not None:
        return n["no"] == t.print_no
    return j["state"] not in PRINTS or j["layer"] is None or j["layer"] >= n["seen"]        # after a restart: a print never goes back


def choose(pid: str, layer, task) -> None:
    """Set or change the wish for the running print. task: the print the page showed."""
    t = live.printers.get(pid)
    if not t or t.state.get("status") != "connected" or not t.fresh:
        raise logic.InventoryError("Printer is not connected")
    j = bambu.job(t.snapshot())
    now = j["task"] or j["name"]
    if j["state"] not in PRINTS or not now or task != j["task"]:
        raise logic.InventoryError("This print is over already")
    if j["two_d"] or j["calibration"] or not j["layers"] or j["layer"] is None:
        raise logic.InventoryError("The layers of this print are not known")
    if type(layer) is not int or not j["layer"] < layer <= j["layers"]:
        raise logic.InventoryError("Choose a layer that is still to come")
    with _lock:
        _put(pid, {"id": secrets.token_hex(6), "layer": layer, "task": now, "name": j["name"], "seen": int(j["layer"]), "no": t.print_no,
                   "run": time.monotonic()})
    _wake.set()


def drop(pid: str) -> None:
    with _lock:
        if pid in _notes:
            _put(pid, None)


def of(pid: str) -> Optional[int]:
    """The layer waited for, for the printer's card. Never an error: the card has more to show."""
    try:
        return _notes[pid]["layer"] if pid in _notes else None
    except Exception:
        return None


def look(pid: str) -> bool:
    """One look at a printer with a wish. True when it is settled: told, or its print is over."""
    n, t = _notes.get(pid), live.printers.get(pid)
    if not n:
        return False
    if t and (t.state.get("status") != "connected" or not t.fresh):
        return False            # out of reach: the first report after that tells
    j = bambu.job(t.snapshot()) if t else None
    if j and not j["state"]:
        return False
    now, there, over = time.monotonic(), False, not j or not _same(n, t, j)
    if not over:
        there = j["layer"] is not None and j["layer"] >= n["layer"]
        if j["state"] in PRINTS:
            over = there
        elif j["state"] == "finish":
            over, there = True, there and now - n.get("run", now - LATE_S) < LATE_S
        elif j["state"] in ("failed", "idle"):
            over, there = True, False
        else:
            return False
    if over:
        if there:       # told first: if that fails, the next look does it again. The id keeps it to one message
            name, pn = jobnames.of_job(j) or bambu.name_of(pid), live.printer_label(pid)
            tpl = "Layer {2} reached on {1}: {0}" if pn else "Layer {2} reached: {0}"
            notices.add("print", f"layer:{n['id']}", tpl, [name, pn, n["layer"]], "info", "view:printerview", printer=pid)
        with _lock:
            if _notes.get(pid) is n:        # not one set meanwhile
                try:
                    _put(pid, None)
                except OSError as e:        # the disk is full: gone all the same
                    _notes.pop(pid, None)
                    log.warning("Not stored: %s", e)
        return True
    if j["state"] in PRINTS:
        n.update(run=now, no=t.print_no, task=j["task"] or n["task"], name=j["name"] or n["name"])
        if j["layer"] is not None and j["layer"] != n["seen"]:
            n["seen"] = int(j["layer"])
            if now - n.get("saved", 0) > SAVE_S:
                n["saved"] = now
                with _lock:
                    _store(_notes)
    return False


def look_all() -> None:
    settled = False
    for pid in list(_notes):
        try:
            settled |= look(pid)
            _said.pop(pid, None)
        except Exception as e:      # the other printers are still looked at, and this one again at the next look
            if _said.get(pid) != repr(e):
                _said[pid] = repr(e)
                log.warning("Layer message (%s): %r", pid, e)
    if settled:
        live.broadcast({"type": "notices", **notices.unread()})
        live.broadcast({"type": "changed"})


def _run() -> None:
    while True:
        _wake.wait(EVERY if _notes else None)
        _wake.clear()
        try:
            look_all()
        except Exception as e:
            log.warning("Layer message: %r", e)


def start() -> None:
    threading.Thread(target=_run, daemon=True, name="layer-note").start()
