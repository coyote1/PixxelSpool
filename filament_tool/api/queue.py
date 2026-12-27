"""Print queue."""
from __future__ import annotations

import time
from typing import Optional

from .. import archive, bambu, db, logic, planned, planned_check, printqueue, push, settings, startcmd
from ..live import broadcast, printers
from ..web import Body, Router
from . import control, printfiles, signin

router = Router()


def _queue_printers() -> list:
    out = []
    for pid in list(printers):
        cfg, t = bambu.get(pid) or {}, printers.get(pid)
        snap = t.snapshot() if t else {}
        jb = bambu.job(snap) if t else {}
        noz = bambu.nozzle_sizes(snap) if t else []      # mounted, and on the H2C also those in its hotend rack
        out.append({"id": pid, "name": bambu.name_of(pid), "model": bambu.model_name(cfg.get("serial") or ""), "nozzles": noz,
                    "online": bool(t and t.state.get("status") == "connected"), "state": jb.get("state") or "",
                    "left_min": jb.get("remaining_min") or 0, "job": jb.get("name") or "",
                    "pending": control.starting(pid) or pid in printfiles.reprinting, "known": bool(t and bambu.startable(t)),
                    "module": bambu.module_there(t)})
    return out


def view() -> dict:
    with db.session() as conn:
        rows = printqueue.rows(conn)
    prs = _queue_printers()
    metas = {}
    for e in rows:
        if e["sha"] not in metas:
            metas[e["sha"]] = archive.meta(e["sha"])
        e["meta"] = metas[e["sha"]]
    pl = printqueue.plan(rows, prs)
    # ready only when the button would start it: the slots must be picked without asking anyone (as queue_start_next
    # picks). Else it waits for a person (held: the printer it would start on, the "Start" in the queue still opens the
    # dialog), and Home Assistant does not say "the next print waits".
    checks = planned_check.all_problems(rows)
    for e in rows:
        info, p = pl["entries"][e["id"]], checks.get(e["id"])
        if p:
            info["problem"] = p
        if info.get("ready"):
            # it did not start by itself because of its filament: no button starts it either before somebody has looked
            why = (ASK if p["code"] == "short" else HOLD[1]) if p else pick_slots(e, info["ready"])[1]
            if p or why in HOLD:
                info.update(ready=None, held=info["ready"], why=why)
        elif e["start_at"] and info["printer_now"]:       # planned: what stands in its way as things are now
            pr = next(x for x in prs if x["id"] == info["printer_now"])
            info["occupied"] = pr["state"] in bambu.BUSY or pr["pending"]
            info["waits"], info["module"] = planned.waits(e), pr["module"]
            info["clear"] = e["clear"] is not None and not info["occupied"] and planned.mark(pr["id"]) == e["clear"]
            info["mismatch"] = bool(p) and p["code"] in ("color", "side")
            if e["dry_h"]:
                info["dry"] = planned.dry_view(e)
    for pid, v in pl["printers"].items():
        if v["ready"]:      # the same for every printer: a further copy may find other filament there than the first one
            e = next(x for x in rows if x["id"] == v["next"])
            info = pl["entries"][e["id"]]
            v["ready"] = info.get("ready") == pid if info["printer_now"] == pid else pick_slots(e, pid)[0] is not None
    out = []
    for e in rows:
        m = e.pop("meta") or {}
        e["stuck"] = planned_check.stuck(e)
        e.pop("dry_st"); e.pop("seen"); e.pop("hold")
        plate = next((x for x in m.get("plates") or [] if x["plate"] == e["plate"]), {})
        out.append({**e, **pl["entries"][e["id"]], "name": m.get("name") or "", "model": m.get("model") or "", "nozzles": m.get("nozzles") or [], "gone": not m,
                    "plates": len(m.get("plates") or []), "grams": plate.get("grams"), "minutes": plate.get("minutes"),
                    "filaments": plate.get("filaments") or []})
    return {"entries": out, "printers": [{"id": p["id"], "name": p["name"], "model": p["model"], "nozzles": p.get("nozzles") or [], "online": p["online"], "said_empty": planned.said_empty(p["id"]),
                                          "state": p["state"], "job": p["job"], **pl["printers"][p["id"]],
                                          "sending": printfiles.sending_q.get(p["id"]), "starting": p["id"] not in printfiles.sending_q and p["pending"],
                                          "module": p["module"]} for p in prs]}


@router.get("/api/queue")
def queue_get():
    return view()


@router.post("/api/queue")
def queue_add(payload: dict = Body()):
    """{sha, plate (or plates: a list, an entry for each), printer (none: the next free fitting one), copies, prefer: {filament id: product id}}"""
    if not isinstance(payload.get("sha"), str):
        raise logic.InventoryError("Invalid request")
    try:
        with db.session(write=True) as conn:
            more = (payload.get("printer"), payload.get("copies", 1), payload.get("prefer"))
            qid = printqueue.add_plates(conn, payload["sha"], payload["plates"], *more)[0] if payload.get("plates") is not None \
                else printqueue.add(conn, payload["sha"], payload.get("plate"), *more)
    except ValueError as e:
        raise logic.InventoryError(str(e))
    broadcast({"type": "queue"})
    return {"id": qid, **view()}


def _plan(conn, qid: int, payload: dict, prs: list, marks: dict) -> None:
    if payload["start_at"] is None:
        printqueue.unplan(conn, qid)
        return
    signin.adv_check()          # as for every other way to start a print
    e = next((r for r in printqueue.rows(conn) if r["id"] == qid), None)
    pid = str(payload.get("on") or (e or {}).get("printer") or "")
    if not e:
        raise ValueError("No longer in the queue")
    if pid not in printers:
        raise ValueError("Printer is not connected")
    if pid not in printqueue.plan([{**e, "meta": archive.meta(e["sha"]), "printer": None}], prs)["entries"][qid]["fits"]:
        raise ValueError("Sliced for another printer model")
    # asked false: the question was left out ("Don't show again"), which only holds while nothing was printed since the last yes
    # own: the yes given for this entry still stands, also on a printer that names no last print
    own = e["printer"] == pid and e["clear"] is not None and e["clear"] == marks.get(pid) and not planned._unseen(pid, e["seen"], time.time())
    clear = payload.get("clear") is True and (payload.get("asked") is not False or own or planned.said_empty(pid))
    printqueue.plan_at(conn, qid, payload["start_at"], pid, marks.get(pid) if clear else None,
                       payload.get("dry"))


@router.get("/api/queue/{qid}/drying")
def queue_drying(qid: int, on: str = "", at: float = 0):
    """How the AMS would dry before this print starts by itself on this printer: {can, units: [{name, temp, hours}], why}, and
    what stands in its way with the filament loaded now, when it starts at that time (problem)."""
    with db.session() as conn:
        e = next((r for r in printqueue.rows(conn) if r["id"] == qid), None)
    if not e:
        raise logic.InventoryError("No longer in the queue")
    units, why = planned.dry_units(e, on)
    return {"can": units is not None, "units": units or [], "why": why, "problem": planned_check.at(e, on, at) if at > 0 else None}


@router.patch("/api/queue/{qid}")
def queue_change(qid: int, payload: dict = Body()):
    """{printer, copies, prefer}; {start_at: seconds since 1970, on: printer, clear: the build plate is empty,
    asked: false: without the question, dry: hours the AMS dries before}: it starts by itself then (start_at null: no more); {clear: true}: the build plate of a planned print is empty again."""
    # looked at before the session below: control.starting may write to the database itself. The mark first: a print that begins
    # after it makes it an old one
    prs, marks, busy, said = _queue_printers(), {}, set(), None
    for pid in list(printers):
        m = planned.mark(pid)
        if planned.free(pid) and not planned.module(pid):       # with the module on, its mat may lie there: no yes counts
            marks[pid] = m
        elif planned.busy(pid):
            busy.add(pid)
    try:
        with db.session(write=True) as conn:
            was = next((r for r in printqueue.planned(conn) if r["id"] == qid), None)
            printqueue.change(conn, qid, payload)
            if "start_at" in payload:
                _plan(conn, qid, payload, prs, marks)
                said = str(payload.get("on") or "") if payload.get("clear") is True and payload.get("asked") is not False else None
            elif payload.get("clear") is True:
                row = next((r for r in printqueue.planned(conn) if r["id"] == qid), None)
                if row and planned.module(row["printer"]):
                    raise ValueError(planned.MODULE)
                if row and row["printer"] not in marks:
                    raise ValueError("The printer is still printing" if row["printer"] in busy else "Printer is not connected")
                if row:
                    signin.adv_check()
                    printqueue.set_clear(conn, qid, marks[row["printer"]])
                    said = row["printer"]
            planned.withdrawn(qid, payload)
    except ValueError as e:
        raise logic.InventoryError(str(e))
    planned.dropped(was)
    if "start_at" in payload or "prefer" in payload:
        planned_check.shown(qid)
    if said in marks:
        planned.said(said, marks[said])
    broadcast({"type": "queue"})
    return view()


@router.put("/api/queue/order")
def queue_order(payload: dict = Body()):
    with db.session(write=True) as conn:
        printqueue.order(conn, payload.get("ids"))
    broadcast({"type": "queue"})
    return view()


@router.delete("/api/queue/{qid}")
def queue_remove(qid: int):
    with db.session(write=True) as conn:
        was = next((r for r in printqueue.planned(conn) if r["id"] == qid), None)
        printqueue.remove(conn, qid)
    for pid, row in list(control.sent_entry.items()):     # removed while its print starts: it does not come back when that fails
        if row["id"] == qid:
            control.sent_entry.pop(pid, None)
    planned.dropped(was)
    broadcast({"type": "queue"})
    return view()


# why the button cannot start an entry that is next: a person has to pick the slots ("Start" in the queue)
HOLD = (str(logic.InventoryError("No loaded slot with the right material for every filament: start it in PixxelSpool")),
               str(logic.InventoryError("Start it in PixxelSpool: the colors do not match the AMS")),
               str(logic.InventoryError("PixxelSpool does not know the model of this printer: check that the file was sliced for it.")))


ASK = str(logic.InventoryError("Start it in PixxelSpool: the filament may not be enough"))


def sided(e: dict, pid: str, slots: list) -> tuple:
    """For archive.auto_pick on a printer with two nozzles: the slots with the nozzle they feed, and {filament id: the one it was sliced for}."""
    sides = bambu.slot_sides(printers[pid].snapshot()) if pid in printers else {}
    need = {f["id"]: f["side"] for f in startcmd.plate(archive.path(e["sha"]), e["plate"])["fils"]} if sides else {}
    return [{**x, "side": sides.get(x["gid"] if x["gid"] >= bambu.HT_BASE else x["gid"] // 4)} for x in slots], need


def pick_slots(e: dict, pid: str) -> tuple:
    """The slots for a queue entry on this printer without asking anyone: ({filament id: gid}, "") or (None, why)."""
    try:
        p = next((x for x in printfiles.archive_plan(e["sha"])["printers"] if x["id"] == pid), None)
        plate = next((x for x in (archive.meta(e["sha"]) or {}).get("plates") or [] if x["plate"] == e["plate"]), {})
    except logic.InventoryError as ex:
        return None, str(ex)
    if not p or p["why"]:
        return None, p["why"] if p else "Printer is not connected"
    if not p["model"] and (archive.meta(e["sha"]) or {}).get("model") and e.get("printer") != pid:       # nobody chose this printer for it
        return None, HOLD[2]
    if not plate or not plate.get("filaments") or any(not any(archive._same_type(fe["type"], s["type"]) for s in p["slots"]) for fe in plate.get("filaments") or []):
        return None, HOLD[0]
    # Q3: as the "Print again" dialog picks: the replacement colours chosen for the entry, else the same material in a
    # close colour, one colour per slot. Anything less sure is left to a person.
    slots, need = sided(e, pid, p["slots"])
    pick = archive.auto_pick(plate.get("filaments") or [], slots, e.get("prefer"), need)
    return (pick, "") if pick is not None else (None, HOLD[1])


TOLD_S = 8       # a spool without a Bambu tag: so long the printer has to repeat what it was just told about the slot (control.send_slot)


def _told(pid: str, name: str, material: str) -> bool:
    """The printer names this material for the slot. Until then it has nothing or the spool before in there."""
    until = time.monotonic() + TOLD_S
    while pid in printers:
        if any(s["name"] == name and archive._same_type(material, s["type"]) for s in printfiles.loaded(pid)):
            return True
        if time.monotonic() > until:
            break
        time.sleep(0.25)
    return False


def _waits_for(e: dict, pid: str, sp: dict) -> int:
    """Is this waiting print one for the spool just assigned to a slot? 2: it asks for its colour, or for this spool. 1: another
    colour, but nothing loaded has the one of the file. 0: no. Only prints with one filament: with several a person decides."""
    if e["gone"] or e["start_at"] or len(e["filaments"]) != 1 or pid not in e["fits"] or e["printer"] not in (None, pid):
        return 0
    try:
        p = next((x for x in printfiles.archive_plan(e["sha"])["printers"] if x["id"] == pid), None)
    except logic.InventoryError:
        return 0
    if not p or p["why"]:
        return 0
    fe, slots = e["filaments"][0], sided(e, pid, p["slots"])
    slots, side = slots[0], slots[1].get(fe["id"])
    slots = [s for s in slots if not side or not s.get("side") or s["side"] == side]
    if not any(s["name"] == sp["ams_slot"] for s in slots) or not archive._same_type(fe["type"], db.material(sp["line"])):
        return 0
    want = (e.get("prefer") or {}).get(str(fe["id"]))
    if want:        # somebody chose a filament for it already
        return 2 if want == sp["product_id"] else 0
    if archive.de00(fe["color"], sp["hex"]) <= archive.COLOR_TOL:
        return 2
    return 0 if any(s["name"] != sp["ams_slot"] and archive._same_type(fe["type"], s.get("type"))
                    and archive.de00(fe["color"], s.get("color")) <= archive.COLOR_TOL for s in slots) else 1


@router.get("/api/queue/for/{spool_id}")
def queue_for_spool(spool_id: int):
    """The waiting print to offer after a spool was assigned to an AMS slot: {"entry": {id, sha, plate, name, printer, prefer}}
    or {"entry": None}. Nothing starts here, "Start" opens the window as in the queue."""
    if not signin.adv_allowed():
        return {"entry": None}
    with db.session() as conn:
        r = conn.execute("SELECT s.ams_slot, s.printer_id, s.product_id, p.hex, l.name AS line FROM spools s JOIN products p ON p.id = s.product_id "
                         "JOIN lines l ON l.id = p.line_id WHERE s.id = ? AND s.ams_slot IS NOT NULL AND s.status != 'empty'", (spool_id,)).fetchone()
    if not r:
        return {"entry": None}
    v, pid = view(), r["printer_id"] or "p1"
    pr = next((p for p in v["printers"] if p["id"] == pid), None)
    if not pr or not pr["online"] or pr["busy"]:
        return {"entry": None}
    mat = db.material(r["line"])
    if not any(len(e["filaments"]) == 1 and not e["gone"] and not e["start_at"] and archive._same_type(e["filaments"][0]["type"], mat) for e in v["entries"]) \
            or not _told(pid, r["ams_slot"], mat):
        return {"entry": None}
    v = view()
    best, how = None, 0
    for e in v["entries"]:
        n = _waits_for(e, pid, dict(r))
        if n > how:
            best, how = e, n
        if n == 2:
            break
    if not best:
        return {"entry": None}
    return {"entry": {"id": best["id"], "sha": best["sha"], "plate": best["plate"], "name": best["name"], "printer": pid,
                      "prefer": {**(best.get("prefer") or {}), str(best["filaments"][0]["id"]): r["product_id"]}}}


def start_next(pid: str) -> str:
    """Start the next print of the queue on this printer (a button at the printer, taught here or pressed via the Home
    Assistant integration: pressing it says the build plate is empty). Only what "Start" in the queue would start; the slots are picked by material and color. Returns its name."""
    v = view()
    pr = next((p for p in v["printers"] if p["id"] == pid), None)
    if not pr:
        raise logic.InventoryError("Printer is not connected")
    e = next((x for x in v["entries"] if pr["ready"] and x["id"] == pr["next"]), None)
    if not e:
        held = next((x for x in v["entries"] if x.get("held") == pid), None)
        if held:
            raise logic.InventoryError(held["why"])
        if pr.get("busy"):
            raise logic.InventoryError("The printer is still printing")
        if not pr.get("online"):
            raise logic.InventoryError("Printer is not connected")
        if not bambu.startable(printers.get(pid)):
            raise logic.InventoryError("The printer has not reported its state yet")
        if planned.module(pid):
            raise logic.InventoryError(planned.MODULE)
        more = next((x for x in v["entries"] if x["id"] == pr["next"]), None)       # a further copy whose filament is not there
        if more and (why := pick_slots(more, pid)[1]):
            raise logic.InventoryError(why)
        raise logic.InventoryError("Nothing in the queue for this printer")
    start_entry(e, pid)
    return e["name"]


def start_entry(e: dict, pid: str, plan: bool = False) -> None:
    """plan: it starts by itself at its time (planned.py)."""
    pick, why = pick_slots(e, pid)
    if pick is None:
        raise logic.InventoryError(why)
    printfiles.send_print(e["sha"], {"printer": pid, "plate": e["plate"], "slots": {str(k): v for k, v in pick.items()},
                                     "bed_leveling": "auto", "timelapse": False, "queue": e["id"]}, auto=True, plan=e if plan else None)


@router.post("/api/queue/next")
def queue_next_start(payload: dict = Body()):
    """Start the next print of the queue on a printer ({printer}): the "Start next print" button of the Home Assistant
    integration."""
    if "start_next" in (settings.load().get("ha_off") or []):     # the entity switched off in Options › Home Assistant
        raise logic.InventoryError("“Start next print” is switched off in PixxelSpool (Options › Devices and connections › Home Assistant)")
    try:
        return {"ok": True, "name": start_next(str(payload.get("printer") or ""))}
    except logic.InventoryError as e:       # Home Assistant shows it as it comes
        raise logic.InventoryError(push._tr(str(e))) from e


def plate_of(e: dict) -> str:
    """What follows the name when the file of this entry has several plates (" · Plate 2"): they all have the same name."""
    return " · " + push._tr("Plate {0}").format(e["plate"]) if (e.get("plates") or 0) > 1 else ""


def queue_next(pid: str) -> Optional[tuple]:
    """The name of the print that comes next on this printer (for the notice when a print has finished)."""
    try:
        v = view()
    except Exception:
        return None
    nid = next((p["next"] for p in v["printers"] if p["id"] == pid), None)
    e = next((x for x in v["entries"] if x["id"] == nid), None)
    return (e["name"], plate_of(e)) if e else None     # printers a print file is being sent to right now (archive_print)
