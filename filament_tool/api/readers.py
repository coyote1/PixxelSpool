"""Wireless readers and the PixxelScale."""
from __future__ import annotations

import logging
import os
import time
from typing import Optional

from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import clock_ng, clocks, db, findreader, halink, host, learning, logic, newdevices, scale, scales, settings, stickers, wireless_reader
from ..live import broadcast, printers
from ..web import Body, Router
from . import access, ams, audit, control, machines, scans

router = Router()

# ---------------------------------------------------------------- wireless readers (ESP32 + PN532 over Wi-Fi)

_wlog = logging.getLogger("wreader")


def _wreader_changed() -> None:
    newdevices.changed()
    broadcast({"type": "wreaders", **wireless_reader.summary()})


wireless_reader.set_listener(_wreader_changed)
newdevices.broadcast = broadcast
halink.set_listener(lambda: broadcast({"type": "halinks"}))


def _wreader_auth(request: Request):
    r = wireless_reader.authenticate(request.headers.get("authorization", ""))
    if r is None:
        return None, JSONResponse({"error": "unknown reader"}, status_code=401)
    return r, None


@router.get("/api/wreader")
def wreader_list(request: Request):
    """Paired readers, plus the addresses a reader can reach PixxelSpool on (its setup page asks for one)."""
    port = (request.scope.get("server") or (None, None))[1]
    suffix = f":{port}" if port and str(port) != "80" else ""
    addrs = [f"http://{host.lan_ip()}{suffix}"] + ([f"http://{host.mdns_name()}{suffix}"] if host.mdns_name() else [])
    # web installer for the reader firmware (env PIXXELSPOOL_READER_INSTALLER: a local copy, e.g. web/build.sh --serve)
    installer = os.environ.get("PIXXELSPOOL_READER_INSTALLER") or "https://pixxelhoff.github.io/PixxelSpool/reader/"
    return {**wireless_reader.listing(), "addresses": addrs, "installer": installer}


@router.post("/api/wreader/code")
def wreader_code(payload: dict = Body({})):
    """Start pairing: a 6-digit code the user types into the reader's setup page (or cancel it with {"cancel": true})."""
    if payload.get("cancel"):
        wireless_reader.cancel_code()
        return {"ok": True}
    return wireless_reader.new_code()


@router.post("/api/wreader/find")
def wreader_find():
    """Readers, scales and clocks in the home network that are not paired here yet (takes about 2 seconds)."""
    return {"devices": findreader.find()}


@router.post("/api/wreader/find/pair")
def wreader_find_pair(request: Request, payload: dict = Body()):
    """{"name"}: one of the devices found before; it gets the address and the code from here and pairs itself
    (a clock is added with its address)."""
    port = (request.scope.get("server") or (None, None))[1]
    name = str(payload.get("name") or "")
    try:
        out = findreader.pair(name, f":{port}" if port and str(port) != "80" else "")
    except findreader.FindError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    newdevices.paired(name)
    return out


@router.post("/api/wreader/new")
def wreader_new(payload: dict = Body({})):
    """An open page in front of somebody asks for this every 20 seconds: only then new devices are looked for
    ({"quick": true}: more often). They come as {"devices"} and, as soon as one shows up, as the event "newdevices"."""
    return {"devices": newdevices.watch(payload.get("quick") is True)}


@router.post("/api/wreader/new/close")
def wreader_new_close(payload: dict = Body()):
    """{"names"}: the card with these new devices was closed, they do not come by themselves again (on any device)."""
    names = payload.get("names")
    newdevices.close([str(n) for n in names[:20]] if isinstance(names, list) else [])
    return {"devices": newdevices.view()}


@router.patch("/api/wreader/{rid}")
def wreader_rename(rid: str, payload: dict = Body()):
    """{"name": "..."} renames a reader, {"sleep_min": 0|5|10|30|60} sets when it goes to sleep (0 = never),
    {"at": {"printer", "slot"}} the external spool holder a PixxelScale is (null: it stands on its own),
    {"step": 1|5|10} how finely it shows and enters the weight, {"auto": bool, "popup": bool, "ask_g": 10|15|25|50, "seat_s", "back_min"} how
    it enters it and when a spool counts as the printer's and as put back (scales.set_weighing), {"clock": {...}} the settings of a pixel clock (clocks.DEFAULTS)."""
    try:
        if "name" in payload:
            wireless_reader.rename(rid, str(payload.get("name") or ""))
        if "at" in payload:
            at = payload["at"]
            if at is not None:
                at = {"printer": str((at or {}).get("printer") or ""), "slot": str((at or {}).get("slot") or "")} if isinstance(at, dict) else {}
                if not any(t["printer"] == at.get("printer") and t.get("name") == at.get("slot") and str(t.get("name")).startswith("External spool") for t in ams.view()):
                    raise logic.InventoryError("This printer has no such spool holder")
            scales.place(rid, at)
        if "step" in payload:
            try:
                scales.set_step(rid, int(payload["step"]))
            except (TypeError, ValueError):
                return JSONResponse({"error": "Unknown accuracy"}, status_code=400)
        if any(k in payload for k in ("auto", "popup", "ask_g", "seat_s", "back_min")):
            try:
                flag = lambda k: bool(payload[k]) if k in payload else None
                num = lambda k: int(payload[k]) if k in payload else None
                scales.set_weighing(rid, flag("auto"), flag("popup"), num("ask_g"), num("seat_s"), num("back_min"))
            except (TypeError, ValueError):
                return JSONResponse({"error": "Unknown limit"}, status_code=400)
        if "clock" in payload:
            try:
                clocks.change(rid, payload["clock"] if isinstance(payload["clock"], dict) else {"": None})
            except ValueError as e:
                return JSONResponse({"error": str(e)}, status_code=400)
        if "sleep_min" in payload:
            try:
                wireless_reader.set_sleep(rid, int(payload["sleep_min"]))
            except (TypeError, ValueError):
                return JSONResponse({"error": "Unknown sleep time"}, status_code=400)
    except KeyError:
        return JSONResponse({"error": "Reader not found"}, status_code=404)
    return wireless_reader.listing()


@router.post("/api/wreader/{rid}/weight/{what}")
def wreader_weigh(rid: str, what: str, spool: int = 0):
    """PixxelScale: the weight that waits is taken (take) or not (keep, the books stay), or the one just taken is
    undone (undo). spool: the one the page showed, in case another hangs there by now."""
    try:
        if what == "take":
            out = scales.take(rid, spool or None)
            if out.get("weigh"):
                return JSONResponse({"error": "The weight was not taken", "weigh": out["weigh"]}, status_code=409)
        elif what == "keep":
            scales.keep_books(rid, spool or None)
        elif what == "undo":
            scales.undo(rid, spool or None)
        else:
            return JSONResponse({"error": "Not found"}, status_code=404)
    except KeyError:
        return JSONResponse({"error": "Reader not found"}, status_code=404)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=409)
    return wireless_reader.listing()


@router.get("/api/yields")
def yields():
    """What was learned from weighing about the consumption, per filament line."""
    with db.session() as conn:
        return {"lines": learning.overview(conn), "need": learning.NEED_G, "on": settings.load().get("weigh_learn") is not False}


@router.post("/api/wreader/{rid}/check/{what}")
def wreader_check(rid: str, what: str):
    """PixxelScale: the answer to what the empty spools say about it (scales.check)."""
    try:
        scales.check(rid, what)
    except KeyError:
        return JSONResponse({"error": "Reader not found"}, status_code=404)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=409)
    return wireless_reader.listing()


@router.post("/api/wreader/{rid}/update")
def wreader_update(rid: str):
    """#129: order a firmware update over Wi-Fi; the reader picks it up with its next hello."""
    try:
        wireless_reader.request_update(rid)
    except KeyError:
        return JSONResponse({"error": "Reader not found"}, status_code=404)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    return wireless_reader.listing()


@router.post("/api/wreader/ng")
def wreader_ng(payload: dict = Body()):
    """A clock with AWTRIX NG: {"host": "192.168.1.20" or "awtrixng-a1b2c3.local", "user", "password" (only when it asks for
    them), "name"; "id": change this one}. PixxelSpool sends it what a pixel clock shows (clock_ng.py); the same address again changes that clock."""
    try:
        r = clock_ng.add(str(payload.get("host") or ""), str(payload.get("name") or ""), str(payload.get("user") or ""), str(payload.get("password") or ""),
                         str(payload.get("id") or ""))
    except (clock_ng.NgError, wireless_reader.PairError) as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    return {**wireless_reader.listing(), "added": r["id"]}


@router.delete("/api/wreader/{rid}")
def wreader_remove(rid: str):
    r = wireless_reader.entry(rid)
    if r and r.get("via"):
        clock_ng.forget(r)
    wireless_reader.remove(rid)
    if r:
        newdevices.removed(r)
    return wireless_reader.listing()


@router.post("/api/wreader/pair")
def wreader_pair(payload: dict = Body()):
    try:
        return wireless_reader.pair(payload.get("code"), payload.get("name"), payload.get("fw"), payload.get("hw"), payload.get("dev"))
    except wireless_reader.PairError as e:
        return JSONResponse({"error": str(e)}, status_code=403)


@router.post("/api/wreader/hello")
def wreader_hello(request: Request, payload: dict = Body({})):
    r, err = _wreader_auth(request)
    if err:
        return err
    out = {**wireless_reader.hello(r, payload, request.client.host if request.client else ""), **stickers.for_wireless(r), **scale.heard(r, payload.get("w"))}      # w: the scale with a display
    return {**out, **scales.heard(r, payload), **clocks.weighed(r, payload)} if payload.get("kind") == "scale" else out


@router.post("/api/wreader/{rid}/test")
def wreader_test(rid: str, payload: dict = Body({})):
    """Pixel clock: show every view that is switched on once ({"view": "scan"}: only this one). "seconds": how long that takes."""
    try:
        return {"seconds": clocks.test(rid, str(payload.get("view") or ""))}
    except KeyError:
        return JSONResponse({"error": "Reader not found"}, status_code=404)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)


@router.post("/api/wreader/scan")
def wreader_scan(request: Request, payload: dict = Body()):
    """A spool on a wireless reader. Answers with what happened, so the reader can beep accordingly:
    "ok" (known, put away, test scan …), "attention" (new or unknown spool: look at the screen), "error"."""
    r, err = _wreader_auth(request)
    if err:
        return err
    wireless_reader.seen(r)
    try:
        tag = wireless_reader.parse_scan(payload)
    except Exception as e:      # malformed data or a tag that is not a Bambu tag
        _wlog.info("Wireless reader %s: unreadable scan (%s)", r["name"], e)
        broadcast({"type": "readerror", "detail": "Tag not readable (not a Bambu tag, or slipped)"})
        clocks.scanned(r["id"], None)
        return {"ok": False, "result": "error"}
    if tag.get("plain") and payload.get("written"):       # no scan: how writing the link onto this sticker went
        stickers.written(r["id"], tag["uid"], str(payload["written"])[:12])
        return {"ok": True, "result": "ok", "kind": "written"}
    tag = stickers.own_tag(tag)
    if r.get("kind") == "scale":
        scales.scanned(r["id"])
    if r.get("at") and scales.ready(r) and (sp := _known_for_scale(tag)):       # hung on its printer: no window with its slot, the weight follows
        if not _is_printing(r["at"]["printer"]):        # else its tag was only read again
            clocks.scanned(r["id"], {"kind": "known", "spool": sp})
            if tag.get("plain"):
                stickers.placed(r["id"], tag["uid"])
                stickers.renew(tag["uid"], _seen_at(request))
                return {"ok": True, "result": "ok", "kind": "known", **stickers.for_wireless(r, tag["uid"])}
        return {"ok": True, "result": "ok", "kind": "known"}
    before = scans.last_scan
    try:
        scans.on_tag(tag, r["id"])
    except Exception as e:
        _wlog.warning("Wireless reader %s: scan failed: %s", r["name"], e)
        return {"ok": False, "result": "error"}
    res = scans.last_scan if scans.last_scan is not before else None
    kind = (res or {}).get("kind")
    out = {"ok": True, "result": "attention" if kind in ("new", "unmapped", "plain", "duplicate") else "ok", "kind": kind}
    if not tag.get("plain"):
        return out
    stickers.renew(tag["uid"], _seen_at(request))
    if kind == "plain" or (res or {}).get("msg") or stickers.pending(tag["uid"]):       # a spool is being chosen for it, or it may take more than one try: the reader asks every few seconds
        out["soon"] = True
    return {**out, **stickers.for_wireless(r, tag["uid"])}


def _seen_at(request: Request) -> Optional[str]:
    """The address this reader reaches PixxelSpool on; None when it is not known as PixxelSpool's. Later links go to the address of
    the last one, so a single wrong one would lead every sticker written after it somewhere else."""
    at, proto = request.headers.get("host") or "", request.headers.get("x-forwarded-proto")
    if at and not access.own_address(request):
        return None
    return f"{proto if proto in ('http', 'https') else request.url.scheme}://{at}/" if at else ""


def _known_for_scale(tag: dict) -> Optional[dict]:
    """A spool from the stock, and nothing is going on that wants the scan (inventory, a list, linking a sticker, the test)."""
    now = time.time()
    if audit.walk["active"] or scans.batch["active"] or stickers.waiting(tag["uid"] if tag.get("plain") else "") or now < scans.testing["until"] or not settings.load().get("setup_done"):
        return None
    with db.session() as conn:
        row = conn.execute("SELECT id FROM spools WHERE tray_uid = ? AND status != 'empty'", (tag["tray_uid"],)).fetchone()
        return logic.get_spool(conn, row["id"]) if row else None


@router.post("/api/wreader/weight")
def wreader_weight(request: Request, payload: dict = Body()):
    """PixxelScale: the spool scanned before hangs on the scale and its weight is steady now. Same body as a scan plus
    "grams" (spool and filament); what happens then: scales.py."""
    r, err = _wreader_auth(request)
    if err:
        return err
    wireless_reader.seen(r)
    try:
        tag = wireless_reader.parse_scan(payload)
    except Exception:
        return {"ok": False, "weigh": "unreadable"}
    if not settings.load().get("setup_done"):
        return {"ok": True, "weigh": "setup"}
    out = scales.arrived(r, str(payload.get("uid") or "").upper(), tag, payload.get("grams"))
    if out.get("weigh") not in ("invalid", "zero"):
        clocks.arrived(r, payload["grams"])
    return {"ok": True, **out}


def _is_printing(pid: str) -> bool:
    return machines.direct(pid) and ((printers[pid].state.get("job") or {}).get("state") or "") in machines.ACTIVE_JOB


def _is_loaded(at: dict):
    """The filament of this external holder sits in a nozzle (None: the printer does not say, or is not connected)."""
    t = printers.get(at["printer"])
    tray = next((x for x in (t.state.get("trays") or []) if x.get("name") == at["slot"]), None) if t and machines.direct(at["printer"]) else None
    return tray.get("loaded") if tray else None


def _scale_hung(spool_id: int) -> None:
    if machines.recent_plain["spool_id"] == spool_id:       # it hangs on the scale: not the one in an AMS slot
        machines.recent_plain.update(spool_id=None)


def _scale_off(spool_id: int, secs: float) -> None:
    """Taken off the scale: with a sticker tag it may go into an AMS slot now, which can't read it."""
    with db.session() as conn:
        row = conn.execute("SELECT 1 FROM spools WHERE id = ? AND tray_uid LIKE 'NFC-%' AND status != 'empty'", (spool_id,)).fetchone()
    if row:
        machines.may_go_in(spool_id, secs)


scales.broadcast = lambda msg: broadcast(msg)
scales.printing = _is_printing
scales.loaded = _is_loaded
scales.on_assigned = lambda tray: next((control.send_slot(t) for t in ams.view(tray["printer"]) if t.get("name") == tray["name"]), None)
scales.on_cleared = lambda tray: next((control.clear_slot(t) for t in ams.view(tray["printer"]) if t.get("name") == tray["name"]), None)
scales.on_hung = _scale_hung
scales.on_off = _scale_off
clocks.get_printers = lambda: printers


@router.get("/api/wreader/{rid}/live")
def wreader_live(rid: str):
    """PixxelScale: its weight right now; while this is asked, the scale reports every second."""
    try:
        return scales.live(rid)
    except KeyError:
        return JSONResponse({"error": "Reader not found"}, status_code=404)


@router.post("/api/wreader/{rid}/scale")
def wreader_scale(rid: str, payload: dict = Body()):
    """PixxelScale: {"do": "zero"} with nothing on it ("empty": true: the user looked), {"do": "calibrate", "g": 1000} with a known weight on it."""
    try:
        return scales.order(rid, str(payload.get("do") or ""), payload.get("g"), payload.get("empty") is True)
    except KeyError:
        return JSONResponse({"error": "Reader not found"}, status_code=404)
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
