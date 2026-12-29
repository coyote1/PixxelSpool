"""Wireless scale with a display (CYD, firmware/esphome-scale): a reader that also weighs and picks spools (scale.py)."""
from __future__ import annotations

import http.client
import logging
import threading

from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import db, findreader, scale, stickers, wireless_reader
from ..web import Body, Router
from .readers import _wreader_auth

router = Router()
_log = logging.getLogger("wreader")


@router.get("/api/wreader/spools")
def scale_spools(request: Request, page: int = 1, per: int = scale.PER_DEFAULT, material: str = "", sort: str = "recent"):
    """One page of spools for the scale's display, plus the materials for a filter row."""
    r, err = _wreader_auth(request)
    if err:
        return err
    wireless_reader.seen(r)
    with db.session() as conn:
        return {**scale.page(conn, page, per, material, sort), "materials": scale.materials(conn)}


@router.post("/api/wreader/lookup")
def scale_lookup(request: Request, payload: dict = Body()):
    """{"id": 12} or a scan as for /api/wreader/scan ({"uid", "blocks"}) -> {"spool": {...} | null}. Only looks.
    Was /api/wreader/find until 1.4, which PixxelSpool now uses to search the network for readers."""
    r, err = _wreader_auth(request)
    if err:
        return err
    wireless_reader.seen(r)
    if payload.get("id") is not None:
        with db.session() as conn:
            return {"spool": scale.find_by_id(conn, payload.get("id"))}
    try:
        tag = stickers.own_tag(wireless_reader.parse_scan(payload))      # a sticker beside a Bambu tag: its spool
    except Exception as e:
        _log.info("Scale %s: unreadable tag (%s)", r["name"], e)
        return JSONResponse({"error": "Tag not readable", "spool": None}, status_code=400)
    with db.session() as conn:
        sp = scale.find_by_tag(conn, tag)
    if sp:
        scale.tag_read(r["id"])
    return {"spool": sp, "uid": tag.get("uid")}


@router.post("/api/wreader/weigh")
def scale_weigh(request: Request, payload: dict = Body()):
    """{"spool_id": 12, "gross_g": 1196}: spool with filament on the scale; PixxelSpool takes off the tare."""
    r, err = _wreader_auth(request)
    if err:
        return err
    wireless_reader.seen(r)
    try:
        res = scale.weigh(r, payload.get("spool_id"), payload.get("gross_g"))
    except scale.Refused as e:
        scale.refused(r["id"])
        return JSONResponse({"error": str(e), "weigh": e.why}, status_code=409)
    scale.weighed(r["id"])
    _log.info("Scale %s: spool %s weighed, %s g gross, %s g left", r["name"], res["spool"]["id"], res["gross_g"], res["rest_g"])
    return res


# ---------------------------------------------------------------- "Weigh" at a spool in PixxelSpool: its page talks to the scale

@router.get("/api/wreader/cyd")
def cyd_scales():
    """The scales with a display that are on and calibrated."""
    return {"scales": [{"id": r["id"], "name": r["name"]} for r in wireless_reader.entries() if r.get("cyd") and scale.ready(r["id"])]}


def _cyd(rid: str):
    r = wireless_reader.entry(rid)
    return r if r and r.get("cyd") else None


def _nudge(ip: str) -> None:
    """The scale asks every 10 seconds what is new: pressing this button on its page it does so at once."""
    try:
        findreader._call(ip, "/button/Ask%20PixxelSpool/press", post=True, timeout=2)
    except (OSError, ValueError, http.client.HTTPException) as e:
        _log.debug("Scale at %s: not nudged (%s)", ip, e)


@router.post("/api/wreader/{rid}/pick")
def cyd_pick(rid: str, payload: dict = Body()):
    """{"spool": 12}: this spool shows on the scale's display and is weighed as soon as it lies on it ({"spool": null}: no longer)."""
    r, sid = _cyd(rid), payload.get("spool")
    if not r:
        return JSONResponse({"error": "Reader not found"}, status_code=404)
    if sid is not None:
        with db.session() as conn:
            if not isinstance(sid, int) or scale.find_by_id(conn, sid) is None:
                return JSONResponse({"error": "Spool not found"}, status_code=404)
    scale.pick(rid, sid)
    if r.get("ip"):
        threading.Thread(target=_nudge, args=(r["ip"],), daemon=True).start()
    return scale.live(rid)


@router.get("/api/wreader/{rid}/pick")
def cyd_live(rid: str):
    """Its weight right now; while this is asked, the scale reports every second."""
    r = _cyd(rid)
    if not r:
        return JSONResponse({"error": "Reader not found"}, status_code=404)
    slow = not scale.watched(rid)
    out = scale.live(rid)
    if slow and r.get("ip"):        # else it hears only with its next hello that it is watched
        threading.Thread(target=_nudge, args=(r["ip"],), daemon=True).start()
    return out
