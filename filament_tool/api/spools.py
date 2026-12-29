"""Everything done with a spool: store, take, return, move, swap, dry, link a tag, several at once."""
from __future__ import annotations

import re
import secrets
import time
from datetime import date, datetime
from typing import Optional

from starlette.requests import Request

from .. import actions, amsmatch, brands, db, live, logic, orderbook, refile, reserves, scales, scanning, settings, shelves, stats, stickers, tidying
from ..live import broadcast, printers
from ..web import Body, Router
from . import machines, pages

router = Router()


@router.post("/api/spools/{spool_id}/price")
def spool_price(spool_id: int, payload: dict = Body()):
    with db.session() as conn:
        out = brands.set_spool_price(conn, spool_id, payload.get("price"))
        stats.fill_costs(conn, spool_id)
    broadcast({"type": "changed"})
    return out


@router.post("/api/spools/{spool_id}/weigh")
def spool_weigh(spool_id: int, payload: dict = Body()):
    for pid, t in list(printers.items()) if live.watch else []:
        live.watch.look(pid, t)         # how far the print is at this moment
    with db.session() as conn:
        res = brands.weigh(conn, spool_id, payload.get("gross_g"), payload.get("net_g"))
    broadcast({"type": "changed"})
    return res


@router.post("/api/spools/{spool_id}/ams-value")
def spool_ams_value(spool_id: int):
    """A weighed spool: use the reading of the AMS again."""
    with db.session() as conn:
        sp = logic.get_spool(conn, spool_id)
        remain = next((t["remain"] for p in list(printers.values()) for t in p.state.get("trays") or []
                       if sp["tray_uid"] and t.get("tray_uuid") == sp["tray_uid"] and t.get("measures", True)
                       and isinstance(t.get("remain"), (int, float)) and t["remain"] > 0), None)
        stats.ams_counts(conn, spool_id, remain)
        out = logic.get_spool(conn, spool_id)
    broadcast({"type": "changed"})
    return out


@router.get("/api/spools/{spool_id}")
def spool(spool_id: int):
    with db.session() as conn:
        return logic.get_spool(conn, spool_id)


_TAG_NUM = {"weight_g": int, "drying_temp_c": int, "drying_time_h": int, "bed_temp_c": int, "hotend_max_c": int,
            "hotend_min_c": int, "length_m": int, "color_count": int, "diameter_mm": float, "spool_width_mm": float}


def _client_tag(t) -> dict:
    """A tag the page sends back (it got it from a scan): numbers as numbers, ids as hex, texts short and plain.
    The page shows these fields and they go into the database, so nothing else may come in this way."""
    if not isinstance(t, dict):
        raise ValueError()
    out = dict(t)
    for k, typ in _TAG_NUM.items():
        if k in out:
            v = out[k]
            out[k] = typ(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and abs(v) < 1e9 else typ(0)
    for k in ("uid", "tray_uid", "color_rgba", "second_color_rgba"):
        if out.get(k) is not None and not re.fullmatch(r"[0-9A-Fa-f]{1,64}", str(out[k])):
            raise ValueError()
    for k in ("variant_id", "material_id", "filament_type", "detailed_type", "production"):
        if out.get(k) is not None:
            out[k] = re.sub(r"[<>\"'&\x00-\x1f]", "", str(out[k]))[:40]
    return out


@router.post("/api/map")
def map_variant(payload: dict = Body()):
    """Map a variant id to a product (or create a new product) and handle the scan again."""
    tag = _client_tag(payload["tag"])
    with db.session() as conn:
        product_id = payload.get("product_id")
        if not product_id:
            np = payload["new_product"]
            product_id = scanning.create_product(conn, np["line"], np["color_name"],
                                                 np.get("bambu_no"), "#" + tag["color_rgba"][:6])
        scanning.map_variant(conn, tag["variant_id"], int(product_id))
        result = scanning.handle_scan(conn, tag, ask_order=True)
    broadcast({"type": "scan", "result": result})
    return result


def order_arg(payload: dict) -> Optional[str]:
    """The order a page names for a spool ("order"), None when it leaves the choice to PixxelSpool."""
    return str(payload["order"])[:20] if payload.get("order") is not None else None


@router.post("/api/spools")
def store(payload: dict = Body()):
    with db.session(write=True) as conn:
        if payload.get("link"):      # not from the open order: it is the unscanned spool of this color already in storage
            r = scanning.handle_scan(conn, _client_tag(payload["tag"]))
            if r["kind"] == "linked":
                db.after_commit(conn, lambda: broadcast({"type": "changed"}))      # not before: the pages would load the storage without it
                return {**r["spool"], "linked": True}
        if payload.get("auto"):      # delivery scan, "store automatically": slot, price and refill are chosen here
            s, new = scanning.store_auto(conn, _client_tag(payload["tag"]), int(payload["product_id"]), payload["auto"] == "reserve",
                                         str(payload.get("prefer") or "")[:20])
            if new:
                db.after_commit(conn, lambda: broadcast({"type": "changed"}))
            return s
        price = brands._price(payload.get("price"))
        # #64: no price typed: the price from the recorded order the spool came with (the oldest one unless the page says which)
        o = None if payload.get("not_ordered") else orderbook.next_order(conn, int(payload["product_id"]), order_arg(payload))
        if price is None and o:
            price = o["price"]
        sw = payload.get("swap")   # storage full: a rarely used color goes into the reserve first, its slot is free
        if isinstance(sw, dict) and sw.get("spool_id") and sw.get("slot_id") == payload.get("slot_id"):
            row = conn.execute("SELECT slot_id, status, ams_slot FROM spools WHERE id = ? AND in_cabinet = 1", (int(sw["spool_id"]),)).fetchone()
            if row and row["slot_id"] == payload["slot_id"]:
                # taken out or locked since the suggestion (as rare_swap): it is not moved behind the user's back
                if row["status"] != "stored" or row["ams_slot"] is not None or payload["slot_id"] in db.slot_locks(conn):
                    raise logic.InventoryError("The suggestion is out of date. Please scan the spool again.")
                reserves.rare_out(conn, int(sw["spool_id"]), str(sw["reserve_id"]))
        s = scanning.store_new(conn, _client_tag(payload["tag"]), int(payload["product_id"]),
                               payload["slot_id"], bool(payload.get("is_refill")), price,
                               bool(payload.get("manual")), bool(payload.get("not_ordered")), (o or {}).get("order") or "", bool(payload.get("force")))
    broadcast({"type": "changed"})
    return s


def _action(fn, spool_id: int, *args):
    with db.session(write=True) as conn:
        res = fn(conn, spool_id, *args)
    broadcast({"type": "changed"})
    return res


@router.post("/api/spools/{spool_id}/take")
def take(spool_id: int):
    return _action(actions.take, spool_id)


@router.post("/api/spools/{spool_id}/return")
def put_back(spool_id: int):
    return _action(actions.put_back, spool_id)


@router.post("/api/spools/{spool_id}/return/undo")
def put_back_undo(spool_id: int):
    return _action(actions.put_back_undo, spool_id)


@router.post("/api/spools/{spool_id}/empty")
def empty(spool_id: int):
    return _action(actions.mark_empty, spool_id)


@router.delete("/api/spools/{spool_id}")
def delete_spool(spool_id: int):
    """Remove a single spool for good (added by mistake, given away ...). Unlike "empty",
    the counter of empty spools stays as it is. The database is backed up first."""
    with db.session() as conn:
        logic.get_spool(conn, spool_id)          # 404-style error if it does not exist
    db.backup("before-delete")
    with db.session() as conn:
        actions.delete_spool(conn, spool_id)
    scales.forget()
    if live.watch:
        live.watch.gone([spool_id])
    broadcast({"type": "changed"})
    return {"ok": True}


def _unlock_arg(payload: dict) -> list:
    """{"unlock": [slot ids]}: locks lifted in the same go as the move, so they stay when the move fails."""
    u = payload.get("unlock")
    if u is None:
        return []
    if not isinstance(u, list) or len(u) > 20:
        raise logic.InventoryError("Invalid request")
    return [str(x) for x in u]


@router.post("/api/spools/{spool_id}/move")
def move(spool_id: int, payload: dict = Body()):
    un = _unlock_arg(payload)
    if not un:
        return _action(actions.move, spool_id, payload["slot_id"], bool(payload.get("manual")), bool(payload.get("force")), payload.get("back") is True, payload.get("there") is True)
    with db.session(write=True) as conn:
        shelves.lock_slots(conn, un, None)
        res = actions.move(conn, spool_id, payload["slot_id"], bool(payload.get("manual")), bool(payload.get("force")), there=payload.get("there") is True)
    broadcast({"type": "changed"})
    return res


@router.post("/api/spools/{spool_id}/refill-on-spool")
def refill_on_spool(spool_id: int, payload: dict = Body()):
    return _action(amsmatch.refill_on_spool, spool_id, bool(payload.get("used_empty_spool")))


@router.patch("/api/spools/{spool_id}")
def patch(spool_id: int, payload: dict = Body()):
    return _action(actions.update_spool, spool_id, payload)


@router.post("/api/spools/{spool_id}/filament")
def filament(spool_id: int, payload: dict = Body()):
    """Correct what filament this spool is (refile.py)."""
    with db.session(write=True) as conn:
        sp = refile.edit(conn, spool_id, payload)
        stats.fill_costs(conn)
    broadcast({"type": "changed"})
    return sp


@router.post("/api/spools/{spool_id}/container")
def spool_container(spool_id: int, payload: dict = Body()):
    """B: the can, box or vacuum bag a spool lies in ("" = open). Its storage slot stays."""
    cid = str(payload.get("container") or "")
    if cid and cid not in {c["id"] for c in settings.load().get("containers") or []}:
        raise logic.InventoryError("Container not found")
    with db.session() as conn:
        if not conn.execute("UPDATE spools SET container = ? WHERE id = ?", (cid or None, spool_id)).rowcount:
            raise logic.InventoryError("Spool not found")
        name = next((c.get("name") or c["kind"] for c in settings.load().get("containers") or [] if c["id"] == cid), "")
        logic.log(conn, spool_id, "container", name or "open")
        sp = logic.get_spool(conn, spool_id)
    broadcast({"type": "changed"})
    return sp


@router.post("/api/spools/{spool_id}/dryer")
def spool_dryer(spool_id: int, payload: dict = Body()):
    """F: the spool goes into the filament dryer for so many hours (0 = taken out early). No device is controlled:
    PixxelSpool only keeps the time and marks the spool as dried when it is over."""
    try:
        hours = float(str(payload.get("hours") or 0).replace(",", "."))
    except ValueError:
        raise logic.InventoryError("Please enter the hours")
    if not 0 <= hours <= 48:
        raise logic.InventoryError("Please enter 0 to 48 hours")     # OPT-13: say the limit
    until = datetime.fromtimestamp(time.time() + hours * 3600).strftime("%Y-%m-%d %H:%M:%S") if hours else None
    with db.session() as conn:
        if not conn.execute("UPDATE spools SET dryer_until = ? WHERE id = ?", (until, spool_id)).rowcount:
            raise logic.InventoryError("Spool not found")
        logic.log(conn, spool_id, "dryer", f"{hours:g} h" if hours else "stopped")
        sp = logic.get_spool(conn, spool_id)
    broadcast({"type": "changed"})
    return sp


@router.post("/api/containers/{cid}/checked")
def container_checked(cid: str):
    """E: the desiccant of these cans or boxes was checked or renewed today."""
    with settings._lock:                # two at the same moment: both are kept
        conts = settings.load().get("containers") or []
        if not any(c["id"] == cid for c in conts):
            raise logic.InventoryError("Container not found")
        settings.save({"containers": [{**c, "checked_at": date.today().isoformat()} if c["id"] == cid else c for c in conts]})
    broadcast({"type": "changed"})
    return {"ok": True}


@router.post("/api/spools/{spool_id}/dried")
def dried(spool_id: int):
    with db.session() as conn:
        if not conn.execute("UPDATE spools SET dried_at = date('now','localtime') WHERE id = ?", (spool_id,)).rowcount:
            raise logic.InventoryError("Spool not found")
        logic.log(conn, spool_id, "dried", "")
        sp = logic.get_spool(conn, spool_id)
    broadcast({"type": "changed"})
    return sp


@router.post("/api/spools/{spool_id}/swapwith")
def swap_with(spool_id: int, body: dict = Body()):
    other = body.get("other")
    if not isinstance(other, int) or isinstance(other, bool):       # a spool id, not true or 1.7
        raise logic.InventoryError("Invalid request")
    un = _unlock_arg(body)
    with db.session(write=True) as conn:
        if un:
            shelves.lock_slots(conn, un, None)
        res = actions.swap_spools(conn, spool_id, other, bool(body.get("force")), body.get("at"))
    broadcast({"type": "changed"})
    return res


@router.post("/api/spools/{spool_id}/reserve")
def reserve(spool_id: int):
    with db.session(write=True) as conn:
        res = reserves.to_reserve(conn, spool_id)
    broadcast({"type": "changed"})
    return res


@router.post("/api/spools/{spool_id}/live")
def spool_live(spool_id: int):
    with db.session(write=True) as conn:
        res = reserves.to_live(conn, spool_id)
    broadcast({"type": "changed"})
    return res


def _spool_stickers(request: Request, spool_id: int) -> dict:
    url = pages.label_bases(request, "")[1] + f"#spool={spool_id}"
    with db.session() as conn:
        sp = logic.get_spool(conn, spool_id)
        return {"url": url, "bambu": bool(sp["tray_uid"]) and not sp["tray_uid"].startswith("NFC-"), "stickers": stickers.of_spool(conn, sp),
                "went_to": stickers.went_to(conn, spool_id)}


@router.get("/api/spools/{spool_id}/stickers")
def spool_stickers(request: Request, spool_id: int):
    """The NFC stickers of a spool and the link that belongs on them."""
    return _spool_stickers(request, spool_id)


@router.post("/api/spools/{spool_id}/stickers")
def spool_sticker_add(request: Request, spool_id: int, payload: dict = Body({})):
    """The next sticker placed on a reader within 90 s belongs to this spool. With "uid": write this one of its again. With "take":
    this one, on another spool or a color sample until now, is for this spool from now on (instead of the one it has)."""
    d = _spool_stickers(request, spool_id)
    if (take := payload.get("take")) and take not in [s["uid"] for s in d["stickers"]]:
        with db.session() as conn:
            take, was = scanning.release_sticker(conn, take)
            if d["bambu"]:
                stickers.bind_spool(conn, take, spool_id)
            else:
                if d["stickers"]:
                    scanning.unlink_plain(conn, spool_id)
                scanning.link_plain(conn, spool_id, {"uid": take, "tray_uid": "NFC-" + take})
        if not d["bambu"]:
            for s in d["stickers"]:
                stickers.drop(s["uid"])
        machines.sticker_moved(take, was, None if d["bambu"] else spool_id)
        broadcast({"type": "changed"})
        return stickers.again(take, {**d, "stickers": [{"uid": take}]}, "spool", spool_id)
    if take or payload.get("uid"):
        return stickers.again(take or payload["uid"], d, "spool", spool_id)
    if d["stickers"] and not d["bambu"]:
        raise logic.InventoryError("This spool already has a tag")
    return stickers.expect("spool", spool_id, d["url"])


@router.delete("/api/spools/{spool_id}/stickers/{uid}")
def spool_sticker_remove(request: Request, spool_id: int, uid: str):
    d = _spool_stickers(request, spool_id)
    if uid in [s["uid"] for s in d["stickers"]]:
        with db.session() as conn:
            if d["bambu"]:
                stickers.forget(conn, uid)
            else:
                scanning.unlink_plain(conn, spool_id)
        stickers.drop(uid)
        broadcast({"type": "changed"})
    return _spool_stickers(request, spool_id)


@router.post("/api/spools/{spool_id}/linktag")
def link_tag(request: Request, spool_id: int, payload: dict = Body()):
    """Link the sticker that was just read ("tag"). The link for phones is written after that."""
    url = pages.label_bases(request, "")[1] + f"#spool={spool_id}"
    with db.session() as conn:
        sp = scanning.link_plain(conn, spool_id, payload.get("tag") or {})
    stickers.queue(sp["tray_uid"][4:], "spool", spool_id, url)
    broadcast({"type": "changed"})
    return {"spool": sp}


@router.post("/api/linktag/cancel")
def link_tag_cancel():
    stickers.cancel()
    return {"ok": True}


@router.post("/api/spools/{spool_id}/notmine")
def not_mine(spool_id: int, payload: dict = Body()):
    """EIN-10: a scan linked the tag to this unscanned spool, but it is a new one: unlinked again, the scanned spool
    is stored as new ({"tag"}: the tag of the scan). Returns the new spool."""
    try:
        tag = _client_tag(payload.get("tag"))
    except ValueError:
        raise logic.InventoryError("Invalid request")
    with db.session(write=True) as conn:
        sp = scanning.unlink_new(conn, spool_id, tag)
    broadcast({"type": "changed"})
    return sp


@router.post("/api/spools/bulk")
def spools_bulk(payload: dict = Body()):
    ids = payload.get("ids") or []
    if not isinstance(ids, list) or not ids:
        raise logic.InventoryError("No spools selected")
    if not all(isinstance(i, int) and not isinstance(i, bool) for i in ids):     # spool ids, not 1.5 or true
        raise logic.InventoryError("Invalid request")
    if payload.get("action") == "delete":
        db.backup("before-delete", series=False)      # several spools at once: always a fresh backup
    global _bulk_undo
    with db.session(write=True) as conn:
        res = actions.bulk(conn, ids, str(payload.get("action") or ""), payload.get("price"))
        if payload.get("action") == "price":
            stats.fill_costs(conn)
    if payload.get("action") == "delete":
        scales.forget()
        if live.watch:
            live.watch.gone([i for i in ids if i not in {x["id"] for x in res["skipped"]}])
    # the undo data stays on the server; the page only gets a token for the "Rückgängig" button
    undo = res.pop("undo", None)
    _bulk_undo = {"token": secrets.token_hex(8), "ts": time.time(), **undo} if undo else None
    res["undo_token"] = _bulk_undo["token"] if _bulk_undo else None
    broadcast({"type": "changed"})
    return res


@router.post("/api/spools/moves")
def spools_moves(payload: dict = Body()):
    """Several moves in one go and in this order, e.g. "All done" after tidying up: {"moves": [{"id", "slot_id"}]}
    ({"id", "reserve": true}: into the reserve; {"id", "hold": true}: held in the hand, no slot until its next move;
    "manual": true with a slot: put there on purpose, "back": true: it lay there before, as for one move). All or none: when one cannot be made, the others are undone as well. One backup before, one refresh after.
    A plan made earlier may name spools used up or deleted since: they are left out, never brought back ("skipped")."""
    items = payload.get("moves")
    if not isinstance(items, list) or not items or len(items) > 5000 \
            or not all(isinstance(x, dict) and isinstance(x.get("id"), int) and not isinstance(x.get("id"), bool)
                       and ("slot_id" in x or x.get("reserve") is True or x.get("hold") is True) for x in items):
        raise logic.InventoryError("Invalid request")
    db.backup("before-tidy", series=False)
    skipped = set()
    with db.session(write=True) as conn:
        for x in items:         # {"id", "reserve": true}: into the reserve of its storage (tidying up: emptied first)
            sid = x["id"]
            row = conn.execute("SELECT status, in_cabinet FROM spools WHERE id = ?", (sid,)).fetchone()
            if row is None or row["status"] == "empty":
                skipped.add(sid)
            elif x.get("reserve") is True and not row["in_cabinet"]:
                continue        # there already: put there on another device meanwhile, or the answer to this got lost on the way
            elif x.get("hold") is True:
                tidying.lift(conn, sid)
            elif x.get("reserve") is True:
                reserves.to_reserve(conn, sid)
            else:
                actions.move(conn, sid, str(x["slot_id"]), x.get("manual") is True, back=x.get("back") is True)
    broadcast({"type": "changed"})
    return {"ok": True, "count": len(items), "skipped": len(skipped)}


_bulk_undo: Optional[dict] = None
UNDO_SECONDS = 600


@router.post("/api/spools/bulk/undo")
def spools_bulk_undo(payload: dict = Body()):
    global _bulk_undo
    u = _bulk_undo
    if not u or payload.get("token") != u["token"] or time.time() - u["ts"] > UNDO_SECONDS:
        raise logic.InventoryError("Nothing left to undo")
    with db.session(write=True) as conn:
        res = actions.bulk_undo(conn, u)
        if u["action"] == "price":
            stats.fill_costs(conn)
    _bulk_undo = None
    broadcast({"type": "changed"})
    return res


@router.post("/api/spools/manual")
def add_manual(request: Request, payload: dict = Body()):
    """A spool added by hand. "sticker": {"uid", "from"}: the sticker of a used-up spool (from) is on this one now."""
    st = payload.get("sticker") if isinstance(payload.get("sticker"), dict) else None
    uid = str(st.get("uid") or "").upper() if st else ""
    with db.session(write=True) as conn:
        link = scanning.free_sticker(conn, int(st["from"]), uid) if st else ""
        fo = payload.get("from_order")
        sp = actions.add_manual(conn, int(payload["product_id"]), bool(payload.get("reserve")), brands._price(payload.get("price")),
                                fo if isinstance(fo, bool) else None, order_arg(payload))
        if st:
            sp = scanning.link_plain(conn, sp["id"], {"uid": uid, "tray_uid": "NFC-" + uid})
            if link:        # until its own is written, a phone finds the new spool by the old link (stickers.went_to)
                conn.execute("UPDATE stickers SET url = ? WHERE uid = ?", (link, uid))
    if st:
        stickers.queue(uid, "spool", sp["id"], pages.label_bases(request, "")[1] + f"#spool={sp['id']}")
        scales.sticker_moved(uid)
        machines.may_go_in(sp["id"])
        broadcast({"type": "restuck", "id": int(st["from"])})       # answered: the other screens stop asking
    broadcast({"type": "changed"})
    return sp
