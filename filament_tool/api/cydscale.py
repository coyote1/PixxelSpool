"""Wireless scale with a display (CYD, firmware/esphome-scale): a reader that also weighs and picks spools (scale.py)."""
from __future__ import annotations

import logging

from starlette.requests import Request
from starlette.responses import JSONResponse

from .. import db, scale, stickers, wireless_reader
from ..live import broadcast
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
        return {"spool": scale.find_by_tag(conn, tag), "uid": tag.get("uid")}


@router.post("/api/wreader/weigh")
def scale_weigh(request: Request, payload: dict = Body()):
    """{"spool_id": 12, "gross_g": 1196}: spool with filament on the scale; PixxelSpool takes off the tare."""
    r, err = _wreader_auth(request)
    if err:
        return err
    wireless_reader.seen(r)
    with db.session(write=True) as conn:
        res = scale.weigh(conn, payload.get("spool_id"), payload.get("gross_g"), src=r["id"])
    _log.info("Scale %s: spool %s weighed, %s g gross, %s g left", r["name"], res["spool"]["id"], res["gross_g"], res["rest_g"])
    broadcast({"type": "changed"})
    return res
