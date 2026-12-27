"""Camera and control of a printer: light, plug, temperatures, movement, filament settings."""
from __future__ import annotations

import logging
import re
import sqlite3
import threading
import time
from typing import Optional

from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse

from .. import bambu, camera, db, kvalues, live, logic, printqueue, push, settings, skipparts
from ..live import broadcast, printer_id, printers
from ..web import Body, Router
from . import access, ams, signin

router = Router()

# ------------------------------------------------------------ camera (opt-in, Options › Printer)
MAX_STREAMS = 24         # live pictures at once, of all printers: each one keeps a thread busy (web.THREADS)
_shown: list = []        # those open now, by the names the pages gave them (t=…)
cameras: dict = {}       # printer id -> camera.Camera, created on first use


class _Pictures(StreamingResponse):
    """Counted as open from its first byte until the viewer is gone. Its generator is no measure: left in the middle, it ends
    whenever Python tidies up."""
    shown = ""

    async def __call__(self, scope, receive, send) -> None:
        _shown.append(self.shown)
        try:
            await super().__call__(scope, receive, send)
        finally:
            _shown.remove(self.shown)


def _cam(pid: str) -> camera.Camera:
    if pid not in cameras:
        cameras[pid] = camera.Camera(lambda: (lambda c: c if c and c.get("on", True) else None)(bambu.get(pid)),
                                     lambda: settings.load().get("camera", "off"))
    return cameras[pid]


def _still(pid: str, wait: float = 12):
    """A picture of the camera now (JPEG), None when it is off or sends nothing."""
    if settings.load().get("camera", "off") == "off" or not bambu.get(pid):
        return None
    cam = _cam(pid)
    hd = cam.get_mode() == "max"      # a single picture: at full resolution there
    jpg, end = None if hd else cam.frame, time.time() + wait
    while not jpg and time.time() < end:
        jpg = cam.wait(cam.seq_hd if hd else cam.seq, timeout=2, hd=hd)[1]
    return jpg


push.picture = lambda pid: _still(pid, 5)       # the push through Home Assistant shows what the camera sees


@router.get("/api/camera")
def camera_info(printer: str = "", t: str = ""):
    """t: the name of a stream the page shows: "open" says whether it still runs. An <img> does not notice its end."""
    return {**_cam(printer_id(printer)).info(), "mode": settings.load().get("camera", "off"), **({"open": t in _shown} if t else {})}


@router.get("/api/camera/snapshot")
def camera_snapshot(printer: str = ""):
    pid = printer_id(printer)
    jpg = _still(pid)
    if not jpg:
        return JSONResponse({"error": _cam(pid).detail or "No camera image"}, status_code=503)
    return Response(jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/api/camera/stream")
def camera_stream(request: Request, printer: str = "", hd: int = 0, raw: int = 0, t: str = ""):
    """MJPEG stream for an <img>. Ends after 10 minutes; the page reconnects. hd=1: full resolution (large window).
    raw=1: the same bytes with a neutral type, read by the page itself in Home Assistant's sidebar. Home Assistant cuts
    the boundary off a multipart type, and Safari refuses to hand a multipart answer to a script."""
    pid = printer_id(printer)
    cfg = bambu.get(pid)
    if settings.load().get("camera", "off") == "off" or not cfg or not cfg.get("on", True):
        return JSONResponse({"error": "Camera is switched off"}, status_code=404)
    cam = _cam(pid)
    if len(_shown) >= MAX_STREAMS:
        return JSONResponse({"error": "Too many camera pictures are open at once"}, status_code=503)

    def pictures():
        start = last = asked = time.time()
        seq = -1
        while time.time() < start + 600:
            if time.time() - asked > 3:     # signed out, the password changed or Home Assistant may not any more: no further picture
                asked = time.time()
                if not access.still_allowed(request):
                    return
            new, jpg = cam.wait(seq, timeout=5, hd=bool(hd))
            fresh = new != seq and jpg
            seq = new
            if not fresh:
                if cam.status == "off" and time.time() > start + 5:
                    return
                # DRU-4: no picture for 20 s and the camera is not running (error, still connecting): end, so the
                # page notices it, asks /api/camera why and shows that
                if cam.status != "on" and time.time() - last > 20:
                    return
                continue
            last = time.time()
            yield b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n"

    out = _Pictures(pictures(), media_type="application/octet-stream" if raw else "multipart/x-mixed-replace; boundary=frame",
                    headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
    out.shown = t
    return out


def _onoff(v) -> bool:
    """"on" of a request from outside (the Home Assistant integration, scripts): true/false, 1/0 or "on"/"off".
    Anything else is an error: the text "off" must never switch something on."""
    if isinstance(v, bool):
        return v
    if v in (0, 1):
        return bool(v)
    if isinstance(v, str) and v.strip().lower() in ("on", "off", "true", "false"):
        return v.strip().lower() in ("on", "true")
    raise logic.InventoryError("“on” must be true or false")


@router.post("/api/printer/light")
def printer_light(payload: dict = Body()):
    """Switch a printer's chamber light: {"on": true|false, "printer": id}."""
    t = printers.get(printer_id(payload.get("printer") or ""))
    if not t:
        raise logic.InventoryError("Printer is not connected")
    on = _onoff(payload.get("on"))
    try:
        t.set_light(on)
    except ValueError as e:
        raise logic.InventoryError(str(e))
    return {"ok": True, "light": "on" if on else "off"}


@router.post("/api/printer/plug")
def printer_plug(payload: dict = Body()):
    """Switch the printer's plug in Home Assistant (Options › Home Assistant): {"printer": id, "on": bool, "force"}.
    Off while it prints only with force (the page asks first)."""
    pid = printer_id(payload.get("printer") or "")
    ent = (settings.load().get("plugs") or {}).get(pid)
    if not ent:
        raise logic.InventoryError("No plug for this printer")
    on = _onoff(payload.get("on"))
    t = printers.get(pid)
    # S10: off without asking only while the printer surely does not print: connected, its state reported since then
    # and idle, finished or failed. Not connected or not known yet: it could be printing, so the page asks first.
    # A print just sent to it counts as printing: until the printer reports it, it still says "finish".
    from . import printfiles
    sent = not on and (pid in printfiles.reprinting or starting(pid))
    if not on and not payload.get("force") and (sent or not (t and bambu.startable(t))):
        if sent or t and t.state.get("status") == "connected" and bambu.job(t.snapshot())["state"] in bambu.BUSY:
            raise logic.InventoryError("The printer is printing")
        raise logic.InventoryError("The printer's state is unknown: switch it off anyway?")
    from .. import homeassistant
    try:
        homeassistant.switch(ent, on)
    except ValueError as e:
        logging.getLogger("homeassistant").warning("Plug %s not switched: %s", ent, e)
        raise logic.InventoryError("Home Assistant did not switch the plug")
    if live.ha:
        p = (live.ha.state.get("plugs") or {}).get(pid)
        if p:
            p["state"] = "on" if on else "off"       # until the next poll says it
        live.ha.reload()
    broadcast({"type": "changed"})
    return {"ok": True, "state": "on" if on else "off"}


@router.post("/api/printer/reread")
def printer_reread(payload: dict = Body()):
    """Let the AMS read a slot's tag again: {"printer": id, "entity": "bambu:<slot>"} (not the external holders).
    Advanced control: only with the option "lan_control" (the printer in LAN-only mode with developer mode), and never while
    it prints: the AMS would pull at the filament."""
    t = ctl_printer(payload)
    ent = str(payload.get("entity") or "")
    try:
        gid = int(ent.split(":", 1)[1]) if ent.startswith("bambu:") else -1
    except ValueError:
        gid = -1
    if gid < 0 or gid in (254, 255) or (16 <= gid < bambu.HT_BASE) or gid > bambu.HT_BASE + 7:
        raise logic.InventoryError("Only AMS slots can be read again")
    try:
        r = t.reread_slot(gid)
    except ValueError as e:
        raise logic.InventoryError(str(e))
    if not r["ok"]:
        logging.getLogger("bambu").info("Printer refused to read %s again: %s", ent, r["reason"])
        raise t.refusal(r)
    return {"ok": True}


def ctl_printer(payload: dict, printing: bool = False):
    """The printer for an advanced control command: the option on (with a password where one is needed), connected,
    not printing (unless printing). Not printing also means: its state is known since it connected, and no print
    just sent to it is still on its way."""
    signin.adv_check()
    t = printers.get(printer_id(payload.get("printer") or ""))
    if not t:
        raise logic.InventoryError("Printer is not connected")
    if bambu.signed(t.snapshot().get("print") or {}):
        raise logic.InventoryError("The printer allows this only in LAN-only mode with developer mode")
    if not printing:
        if bambu.job(t.snapshot())["state"] in bambu.BUSY:
            raise logic.InventoryError("Not while the printer is printing")
        if t.state.get("status") != "connected":
            raise logic.InventoryError("Printer is not connected")
        from . import printfiles
        if starting(t.pid) or t.pid in printfiles.reprinting:
            raise logic.InventoryError("A print file is on its way to this printer already")
        if not bambu.startable(t):
            raise logic.InventoryError("The printer has not reported its state yet")
    return t


# Q4: a print just started: the printer takes a few seconds to report it (until then it still says "finish"), and in
# that time nothing may start a second one (a double press, the queue's next entry)
START_PENDING_S = 90
BACK_S = 15         # after the connection was lost meanwhile: so long the printer has to say what it does, once it is back
sent_entry: dict = {}         # printer id -> the queue entry whose copy was sent to it last, until that print ends
start_pending: dict = {}       # printer id -> {at: when a print was sent, state, task: the printer's job state and task then}


def starting(pid: str) -> bool:
    sp = start_pending.get(pid)
    if sp is None:
        return False
    t = printers.get(pid)
    if t and not (t.state.get("status") == "connected" and t.fresh):
        # out of sight right after the start: it may well print. What it did is decided once it reports again
        sp.update(lost=True, at=max(sp["at"], time.time() - START_PENDING_S + BACK_S))
        return True
    if t and sp.get("conn", t._mqtt) is not t._mqtt and not sp.get("lost"):      # the same, and it was back before anybody looked
        sp.update(lost=True, at=max(sp["at"], time.time() - START_PENDING_S + BACK_S))
    jb = bambu.job(t.snapshot()) if t else {}
    # any change of the state after the start (also to failed, finish or idle: the printer refused it or was done at
    # once) is the printer's answer; a new task id alone is not (some firmware reports it while still showing "finish",
    # and a second start in that moment is what this marker prevents)
    if time.time() - sp["at"] > START_PENDING_S or (t and jb["state"] != sp["state"]):
        if start_pending.pop(pid, None) is None:       # the printer took it up (or never will): its own state counts again
            return False        # another request has just decided it
        none = bool(t) and jb["state"] == sp["state"] and jb["task"] == sp["task"] and not sp.get("calibration")
        # out of sight meanwhile, and without an id of its own the same file printed again looks like the print before: it may
        # be over by now. Not given back then (it would be printed twice), the notice asks to look
        unsure = none and bool(sp.get("lost")) and (not jb["task"] or jb["task"].startswith("local:"))
        # it was switched off meanwhile (or the power was gone): it stands idle now and does not know of any print
        unsure |= bool(t) and bool(sp.get("lost")) and jb["state"] != sp["state"] and jb["state"] not in bambu.BUSY + ("finish", "failed")
        if sp.get("lost") and not none and not unsure and jb["state"] == "finish":
            sent_entry.pop(pid, None)       # printed without having been seen: when the next print there fails, this copy does not come back
        from .. import planned
        planned.answered(pid, None if unsure else not none)
        if none and not unsure:
            t.not_begun()
            queue_tried(pid, False)
        return False
    return True


def queue_tried(pid: str, printed: bool) -> None:
    """The print started last on this printer is over. Not printed (it failed before the first layer, or the printer
    never began): its copy goes back into the queue."""
    row = sent_entry.pop(pid, None)
    if row and not printed:
        try:
            with db.session(write=True) as conn:
                printqueue.back(conn, row)
        except sqlite3.OperationalError:        # e.g. locked: the watcher asks again with its next look
            sent_entry.setdefault(pid, row)
            raise
        broadcast({"type": "queue"})


def _slot_setting(conn, tray: dict) -> Optional[dict]:
    """The spool assigned by hand to a slot, as the printer should know it (ams_filament_setting)."""
    r = conn.execute("SELECT p.hex, p.material_id, l.name AS line FROM spools s JOIN products p ON p.id = s.product_id "
                     "JOIN lines l ON l.id = p.line_id WHERE s.ams_slot = ? AND s.printer_id = ? AND s.ams_bound = 1",
                     (tray["name"], tray.get("printer") or "p1")).fetchone()
    return bambu.filament_setting(db.material(r["line"]) or "PLA", r["hex"], r["material_id"] or "") if r else None


_slot_waits: set = set()        # (printer, slot) a thread already waits for with send_slot


def send_slot(tray: dict) -> None:
    """A spool assigned by hand: with advanced control on, the printer (and so Bambu Studio) is told what it is,
    instead of showing an unknown filament. In the background, a refusal only goes to the log."""
    t = printers.get(tray.get("printer") or "")
    if not signin.adv_allowed() or not t or not str(tray.get("entity", "")).startswith("bambu:") \
            or bambu.signed(t.snapshot().get("print") or {}):
        return
    key = (t.pid, tray["entity"])
    if key in _slot_waits:      # that thread sends what is assigned when the print is over
        return
    _slot_waits.add(key)

    def run():
        # not during a print (that could change what the running print uses): afterwards, checked every minute
        try:
            for _ in range(24 * 60):
                if bambu.job(t.snapshot())["state"] not in bambu.BUSY and not starting(t.pid):
                    break
                time.sleep(60)
                if printers.get(t.pid) is not t:
                    return
            else:
                return
        finally:
            _slot_waits.discard(key)        # before the look at what is assigned: a change from now on has a thread of its own
        with db.session() as conn:
            s = _slot_setting(conn, tray)     # still assigned there?
        if not s or not signin.adv_allowed():
            return
        try:
            r = t.control("slot_info", {"gid": int(tray["entity"].split(":")[1]), **s})
            if not r["ok"]:
                logging.getLogger("bambu").info("Printer did not take the spool for %s: %s", tray["name"], r["reason"])
        except Exception as e:     # noqa: BLE001 - only a convenience
            logging.getLogger("bambu").info("Could not send the spool for %s: %s", tray["name"], e)
    threading.Thread(target=run, daemon=True).start()


def clear_slot(tray: dict) -> None:
    """Nothing hangs at this external holder any more (a PixxelScale says so): with advanced control on, the printer (and so
    Bambu Studio and Home Assistant) no longer names the filament that was there. Never while it prints (scales.py)."""
    t = printers.get(tray.get("printer") or "")
    if not signin.adv_allowed() or not t or not str(tray.get("entity", "")).startswith("bambu:") \
            or bambu.signed(t.snapshot().get("print") or {}):
        return

    def run():
        try:
            gid = int(tray["entity"].split(":")[1])
            if not bambu.tray_at(t.snapshot().get("print") or {}, gid).get("tray_type"):
                return      # nothing set there
            r = t.control("slot_info", {"gid": gid, **bambu.NO_FILAMENT})
            if not r["ok"]:
                logging.getLogger("bambu").info("Printer did not clear %s: %s", tray["name"], r["reason"])
        except Exception as e:     # noqa: BLE001 - only a convenience
            logging.getLogger("bambu").info("Could not clear %s: %s", tray["name"], e)
    threading.Thread(target=run, daemon=True).start()


# what may be sent while a print runs (moving, the extruder and loading may not)
CTL_PRINTING = ("pause", "resume", "stop", "speed", "temp", "fan", "airduct", "dry", "dry_stop", "option", "ams_option", "answer")


CTL_HA = ("pause", "resume", "stop", "speed")       # all the integration sends: its key may do nothing else here


@router.post("/api/printer/ctl")
def printer_ctl(request: Request, payload: dict = Body()):
    """Advanced control as in Bambu Studio's device tab: {"printer", "action", ...} (see BambuThread.control).
    Slots by "entity" (bambu:<gid>); "slot_info" sends the spool assigned to it; "dry" takes the presets."""
    act = str(payload.get("action") or "")
    if getattr(request.state, "ha_key", False) and act not in CTL_HA:
        return JSONResponse({"error": "Not with the key of Home Assistant"}, status_code=403)
    t = ctl_printer(payload, printing=act in CTL_PRINTING)
    a = dict(payload)
    if act == "stop" and payload.get("task") and bambu.job(t.snapshot())["task"] != payload["task"]:      # the question was open for long
        raise logic.InventoryError("This print is over already")
    try:
        if act in ("load", "unload", "slot_info", "ksel", "kset", "kdel"):
            ent = str(payload.get("entity") or "")
            if not re.fullmatch(r"bambu:\d{1,3}", ent):      # DRU-7: no "bambu:-5" or "bambu:x"
                raise ValueError("Invalid request")
            a["gid"] = int(ent.split(":")[1])
        if act == "slot_info":
            tray = next((x for x in ams.view() if x.get("entity") == payload.get("entity") and x["printer"] == printer_id(payload.get("printer") or "")), None)
            with db.session() as conn:
                s = _slot_setting(conn, tray) if tray else None
            if not s:
                raise ValueError("No spool is assigned to this slot")
            a.update(s)
        if act == "ksel":
            return _ksel(t, a)
        if act in ("kset", "kdel"):
            return _kchange(t, a, act == "kdel")
        if act == "calibrate":      # until the printer reports it, nothing else may start
            from . import printfiles
            with printfiles._reprint_lock:      # marked before it is sent: a planned print must not start in between
                if t.pid in printfiles.reprinting or starting(t.pid):
                    raise ValueError("A print file is on its way to this printer already")
                jb = bambu.job(t.snapshot())
                mine = start_pending[t.pid] = {"at": time.time(), "state": jb["state"], "task": jb["task"], "calibration": True}
            r = {"ok": False}
            try:
                r = t.control(act, a)
            finally:
                if not r["ok"] and start_pending.get(t.pid) is mine:
                    start_pending.pop(t.pid, None)
            return _ctl_answer(r)
        return _ctl_answer(t.control(act, a))     # "dry": the softening point comes from the preset (COD-4)
    except ValueError as e:
        raise logic.InventoryError(str(e))
    except (TypeError, KeyError):
        raise logic.InventoryError("Invalid request")


def _ksel(t, a: dict) -> dict:
    """Another flow dynamics profile for a slot; the spool in it keeps it (kvalues.py)."""
    if not kvalues.can(t):
        raise logic.InventoryError("Flow dynamics profiles can be chosen here for printers with one nozzle")
    out = _ctl_answer(t.control("ksel", a))
    tray = next((x for x in ams.view() if x.get("entity") == f"bambu:{a['gid']}" and x["printer"] == t.pid), None)
    sp = (tray or {}).get("spool")
    if sp:
        k = kvalues.slot(t, a["gid"])
        with db.session() as conn:
            kvalues.remember(conn, sp["id"], next((r for r in k["profiles"] if r["cali_idx"] == int(a["cali_idx"])), None), k["nozzle"])
    return out


def _kchange(t, a: dict, delete: bool) -> dict:
    """A flow dynamics profile for the filament of a slot, new, changed ("cali_idx") or deleted; the spools that remember it follow."""
    if not kvalues.can(t):
        raise logic.InventoryError("Flow dynamics profiles can be chosen here for printers with one nozzle")
    p = t.snapshot().get("print") or {}
    fid, idx = bambu.tray_at(p, a["gid"]).get("tray_info_idx") or "", a.get("cali_idx")
    if not (type(idx) is int or idx is None and not delete) or not delete and not (type(a.get("k")) in (int, float) and isinstance(a.get("name"), str)):
        raise ValueError("Invalid request")
    old = t.k_change(fid, idx, delete=True) if delete else t.k_change(fid, idx, a["name"], a["k"])
    if old:
        with db.session(write=True) as conn:
            kvalues.renamed(conn, t.pid, old, bambu.nozzle_dia(p), None if delete else {"name": " ".join(a["name"].split()), "k": round(a["k"], 3)})
    return {"ok": True}


@router.get("/api/printer/objects")
def printer_objects(printer: str = ""):
    """The objects of the running print, to skip some (skipparts.py)."""
    t = ctl_printer({"printer": printer}, printing=True)
    try:
        return skipparts.objects(t)
    except skipparts.SkipError as e:
        raise logic.InventoryError(str(e))


@router.get("/api/printer/objects/pick")
def printer_objects_pick(printer: str = ""):
    """The picture of the plate the objects are picked on (each object in the colour of its id)."""
    t = ctl_printer({"printer": printer}, printing=True)
    try:
        png = skipparts.pick(t)
    except skipparts.SkipError as e:
        raise logic.InventoryError(str(e))
    if not png:
        return JSONResponse({"error": "No picture"}, status_code=404)
    return Response(png, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.post("/api/printer/skip")
def printer_skip(payload: dict = Body()):
    """Skip objects of the running print: {"printer", "print" (from the list of objects), "ids": [identify_id, ...]}."""
    t = ctl_printer(payload, printing=True)
    try:
        return _ctl_answer(skipparts.skip(t, payload.get("ids"), payload.get("print")))
    except skipparts.SkipError as e:
        raise logic.InventoryError(str(e))


@router.get("/api/printer/kvalues")
def printer_kvalues(printer: str = "", entity: str = ""):
    """The flow dynamics of a slot: the K value in use and the printer's profiles for its filament, and the one its spool
    printed with before (by name)."""
    t = ctl_printer({"printer": printer}, printing=True)
    if not re.fullmatch(r"bambu:\d{1,3}", entity):
        raise logic.InventoryError("Invalid request")
    if not kvalues.can(t):
        raise logic.InventoryError("Flow dynamics profiles can be chosen here for printers with one nozzle")
    gid = int(entity.split(":")[1])
    try:
        out = kvalues.slot(t, gid)
    except ValueError as e:
        raise logic.InventoryError(str(e))
    tray = next((x for x in ams.view() if x.get("entity") == entity and x["printer"] == t.pid), None)
    sp = (tray or {}).get("spool")
    if sp:
        with db.session() as conn:
            r = conn.execute("SELECT k_profile FROM spools WHERE id = ?", (sp["id"],)).fetchone()
        out["remembered"] = kvalues.remembered(r and r["k_profile"])
    return out


def _ctl_answer(r: dict) -> dict:
    if not r["ok"]:
        logging.getLogger("bambu").info("Printer refused a command: %s", r["reason"])
        raise bambu.BambuThread.refusal(r)
    if r.get("lost"):
        raise logic.InventoryError("The connection to the printer was lost just now. Check whether it took the command.")
    return {"ok": True}


@router.post("/api/printer/move")
def printer_move(request: Request, payload: dict = Body()):
    """Move an axis (advanced control): {"printer": id, "axis": "X" | "Y" | "Z" (default, the bed), "step": -10 | -1 | 1 | 10}
    (the bed: minus is up, as in Bambu Studio)."""
    t = ctl_printer(payload)
    step, axis = payload.get("step"), payload.get("axis") or "Z"
    if step not in (-10, -1, 1, 10) or axis not in ("X", "Y", "Z"):
        raise logic.InventoryError("Invalid request")
    if getattr(request.state, "ha_key", False) and (axis != "Z" or abs(step) != 10):       # all the integration sends
        return JSONResponse({"error": "Not with the key of Home Assistant"}, status_code=403)
    try:
        return _ctl_answer(t.move_axis(axis, float(step)))
    except ValueError as e:
        raise logic.InventoryError(str(e))


@router.post("/api/printer/home")
def printer_home(payload: dict = Body()):
    """Home all axes (advanced control): {"printer": id}."""
    t = ctl_printer(payload)
    try:
        return _ctl_answer(t.go_home())
    except ValueError as e:
        raise logic.InventoryError(str(e))
