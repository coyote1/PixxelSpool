"""Correcting the filament of a spool from its card: a typo, or PLA instead of PLA Silk.

The material belongs to the line, and a line is shared by all its colors. So a corrected material never renames a line
that has other colors, too: the color (or only this spool) goes to the line it belongs to, which is made if it is missing.
The spool itself stays as it is: number, slot, what is left, dates, note, sticker, history.
"""
from __future__ import annotations

import json
import sqlite3

from . import brands, logic, printqueue, settings
from .logic import InventoryError, get_spool


def _label(sp: dict) -> str:
    return f"{sp['line']} {sp['color_name']}"


def _line(conn: sqlite3.Connection, sp: dict, data: dict, alone: bool) -> int:
    """The line the filament belongs to. alone: nothing else is in its line now, so that one is simply renamed."""
    old = dict(conn.execute("SELECT * FROM lines WHERE id = ?", (sp["line_id"],)).fetchone())
    if not any(k in data for k in ("brand", "material", "extra")):
        return old["id"]
    named = {k: data.get(k) for k in ("brand", "material", "extra")}
    name = " ".join(x for x in (brands._text(named["brand"], 30), brands._text(named["material"], 12), brands._text(named["extra"], 30)) if x)
    if name == old["name"]:
        return old["id"]
    there = [r for r in conn.execute("SELECT id, name FROM lines WHERE brand IS NOT NULL AND id != ?", (old["id"],))
             if r["name"].casefold() == name.casefold()]
    if there:
        return next((r for r in there if r["name"] == name), there[0])["id"]
    if alone:
        return brands.save_line(conn, {"id": old["id"], **named})["id"]
    # a new line starts with the values of the old one; how it is dried only fits the same material
    rest = old["name"][len(old["brand"]):].strip()
    same = rest == named["material"] or rest.startswith(named["material"] + " ") if named["material"] else False
    keep = ["spool_g", "net_g", "price", "count_empty"] + (["dry_temp", "dry_hours"] if same else [])
    if rest == name[len(brands._text(named["brand"], 30)):].strip():      # only the brand was wrong
        keep += ["look", "shop_url"]
    return brands.save_line(conn, {**named, **{k: old[k] for k in keep}})["id"]


def _keep_grams(conn: sqlite3.Connection, spools: list) -> None:
    """A weighed spool still has the grams it had, also when the new line has another full weight (the rest is kept in percent)."""
    for was in spools:
        now = get_spool(conn, was["id"])
        a, b = brands.net_g(was), brands.net_g(now)
        if a != b and was["weighed"] and was["remain_pct"] is not None:
            conn.execute("UPDATE spools SET remain_pct = ? WHERE id = ?", (round(min(100.0, was["remain_pct"] * a / b), 3), was["id"]))


def _move_order(st: dict, sp: dict, new: dict) -> None:
    """The spool came with a recorded order: there, too, it is the other color now. Else one would be on its way for ever."""
    oid, old = sp["order_id"], sp["product_id"]
    o = next((x for x in st["orders"] if isinstance(x, dict) and x.get("id") == oid), None)
    items = list((o or {}).get("items") or [])
    n = next((i for i, it in enumerate(items) if str(it.get("id")) == str(old)), None)
    if n is None:
        return
    it, qty = items[n], max(1, int(items[n].get("qty") or 1))
    one = None if it.get("total") is None else round(it["total"] / qty, 2)
    # joined to a line of the new color at the same price, so that three spools corrected one by one stay one line
    twin = next((x for x in items if str(x.get("id")) == str(new["product_id"]) and x is not it and x.get("paid") == it.get("paid")
                 and bool(x.get("refill")) == bool(it.get("refill")) and bool(x.get("free")) == bool(it.get("free"))
                 and (x.get("total") is None) == (one is None)), None)
    if twin:
        items[items.index(twin)] = {**twin, "qty": int(twin.get("qty") or 1) + 1, **({} if one is None else {"total": round(twin["total"] + one, 2)})}
    else:
        items.insert(n + 1, {**{k: v for k, v in it.items() if k not in ("parcel", "parcels")}, "id": new["product_id"], "name": _label(new), "qty": 1, "total": one})
    if qty == 1:
        del items[n]
    else:
        items[n] = {**it, "qty": qty - 1, "total": None if one is None else round(it["total"] - one, 2)}
    st["orders"] = [{**x, "items": items} if x is o else x for x in st["orders"]]
    lst = []
    for e in st["shop_list"]:      # what is still on its way of that order: this one has arrived
        if e.get("id") == old and e.get("state") == "ordered" and (e.get("order") or "") == oid:
            if int(e.get("qty") or 1) <= 1:
                continue
            e = {**e, "qty": int(e["qty"]) - 1}
        lst.append(e)
    st["shop_list"] = lst


def _give(conn: sqlite3.Connection, spools: list, pid: int) -> None:
    """These spools are the filament pid from now on."""
    all_st = settings.load()
    was = {k: list(all_st.get(k) or []) for k in ("orders", "shop_list")}
    st = dict(was)
    for sp in spools:
        conn.execute("UPDATE spools SET product_id = ?, updated_at = datetime('now', 'localtime') WHERE id = ?", (pid, sp["id"]))
        new = get_spool(conn, sp["id"])
        if sp["slot_id"] and sp["in_cabinet"] and not conn.execute(
                "SELECT 1 FROM spools WHERE slot_id = ? AND product_id = ?", (sp["slot_id"], sp["product_id"])).fetchone():
            # its slot was kept for the wrong color: it is kept for the right one
            conn.execute("UPDATE slot_locks SET product_id = ? WHERE product_id = ? AND EXISTS (SELECT 1 FROM slots s WHERE s.id = ? "
                         "AND s.cabinet = slot_locks.cabinet AND s.row = slot_locks.row AND s.pos = slot_locks.pos)", (pid, sp["product_id"], sp["slot_id"]))
        if sp["order_id"]:
            _move_order(st, sp, new)
    if st != was:
        settings.save(st)


def _tidy(conn: sqlite3.Connection, product_id: int, line_id: int) -> None:
    """The mistyped color and its line go when nothing needs them any more."""
    st = settings.load()
    used = [i.get("id") for o in st.get("orders") or [] if isinstance(o, dict) for i in o.get("items") or [] if isinstance(i, dict)]
    used += [e.get("id") for e in st.get("shop_list") or [] if isinstance(e, dict)] + list(st.get("min_stock") or {})
    used += [p for e in printqueue.rows(conn) for p in e["prefer"].values()]
    if str(product_id) not in map(str, used) and not any(conn.execute(f"SELECT 1 FROM {t} WHERE product_id = ?", (product_id,)).fetchone()
                                                         for t in ("spools", "stickers", "tag_map", "slot_locks", "slot_keep")):
        if conn.execute("SELECT 1 FROM products p JOIN lines l ON l.id = p.line_id WHERE p.id = ? AND l.brand IS NOT NULL", (product_id,)).fetchone():
            brands.delete_color(conn, product_id)
    if not conn.execute("SELECT 1 FROM products WHERE line_id = ? UNION SELECT 1 FROM slot_locks WHERE line_id = ?", (line_id, line_id)).fetchone() \
            and conn.execute("SELECT 1 FROM lines WHERE id = ? AND brand IS NOT NULL", (line_id,)).fetchone():
        brands.delete_line(conn, line_id)


@settings.changes
def edit(conn: sqlite3.Connection, spool_id: int, data: dict) -> dict:
    """Correct the filament of a spool. Either product_id: this spool is that color of the catalog. Or, for a brand of
    one's own: brand, material and extra (together), name, hex, colors, sku; what is not sent stays.
    all: every spool of this filament, else only this one."""
    sp = get_spool(conn, spool_id)
    if sp["tray_uid"] and not sp["tray_uid"].startswith("NFC-"):
        raise InventoryError("The chip of this spool says which filament it is.")
    if data.get("product_id") is not None:
        pid = brands._int(data["product_id"], 1, 10 ** 9)
        if not conn.execute("SELECT 1 FROM products WHERE id = ?", (pid,)).fetchone():
            raise InventoryError("Color not found")
        mine = [sp]
    elif not sp["brand"]:
        raise InventoryError("Bambu Lab lines are already in the catalog")
    else:
        old = dict(conn.execute("SELECT * FROM products WHERE id = ?", (sp["product_id"],)).fetchone())
        of = [get_spool(conn, r["id"]) for r in conn.execute("SELECT id FROM spools WHERE product_id = ? ORDER BY id", (old["id"],)).fetchall()]
        everyone = bool(data.get("all")) or len(of) == 1
        mine = of if everyone else [sp]
        name = brands._text(data.get("name", old["color_name"]), 40)
        color = {"name": name, "hex": data.get("hex", (old["hex"] or "")[:7]), "sku": data.get("sku", old["sku"]), "look": old["look"],
                 "colors": data["colors"] if "colors" in data else _colors_of(old)}
        alone = everyone and not conn.execute("SELECT 1 FROM products WHERE line_id = ? AND id != ?", (old["line_id"], old["id"])).fetchone()
        lid = _line(conn, sp, data, alone)
        twin = next((r["id"] for r in conn.execute("SELECT id, color_name FROM products WHERE line_id = ? AND id != ? ORDER BY color_name = ? DESC",
                                                   (lid, old["id"], name)) if r["color_name"].casefold() == name.casefold()), None)
        if twin is not None:
            pid = twin      # that color is there already: the spools belong to it
        elif everyone:
            pid = old["id"]
            conn.execute("UPDATE products SET line_id = ? WHERE id = ?", (lid, pid))
            brands.save_color(conn, {**color, "id": pid})
        elif lid == old["line_id"] and name.casefold() == old["color_name"].casefold():
            if brands.save_color(conn, {**color, "id": old["id"]}) != old:
                raise InventoryError("Please give this spool another color name, so it can be told apart from the others.")
            pid = old["id"]
        else:
            pid = brands.save_color(conn, {**color, "line_id": lid})["id"]
    if pid != sp["product_id"]:
        _give(conn, mine, pid)
    else:
        conn.executemany("UPDATE spools SET updated_at = datetime('now', 'localtime') WHERE id = ?", [(x["id"],) for x in mine])
    _keep_grams(conn, mine)
    _tidy(conn, sp["product_id"], sp["line_id"])
    now = get_spool(conn, spool_id)
    if _label(now) != _label(sp):
        for x in mine:
            logic.log(conn, x["id"], "refiled", f"{_label(sp)} -> {_label(now)}")
    return now


def _colors_of(p: dict) -> list:
    """The colors of a multi-color filament as save_color takes them."""
    try:
        c = json.loads(p["colors"] or "[]")
    except ValueError:
        return []
    return [str(x)[:7] for x in c] if isinstance(c, list) else []
