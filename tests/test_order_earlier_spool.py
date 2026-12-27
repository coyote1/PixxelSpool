"""A spool added in the morning, its color ordered in the afternoon: it did not come with that order."""
from helper import done, ok

from filament_tool import actions, db, orderbook, settings, shoplist

db.init()
with db.session(write=True) as conn:
    a = conn.execute("SELECT id FROM products WHERE sold_as IS NULL ORDER BY id LIMIT 1").fetchone()["id"]
    early = actions.add_manual(conn, a)["id"]
    conn.execute("UPDATE spools SET created_at = datetime('now', 'localtime', 'start of day') WHERE id = ?", (early,))
    shoplist.toggle_noted(conn, a, True, 2)
    oid = orderbook.record_order(conn, [{"id": a, "qty": 2, "total": 40}])["id"]
    way = lambda: sum(e["qty"] for e in shoplist.noted(conn, settings.load()) if e["order"] == oid)
    came = lambda: orderbook.order_lines(conn, oid)["lines"][0]["arrived"]
    ok("nothing came in yet", came() == 0, came())
    orderbook.edit_order(conn, oid, lines=[{"id": a, "qty": 2, "total": 44}])
    price = lambda i: conn.execute("SELECT price FROM spools WHERE id = ?", (i,)).fetchone()["price"]
    ok("the older spool does not get the price of the order", price(early) is None, price(early))
    orderbook.edit_order(conn, oid, lines=[{"id": a, "qty": 3, "total": 60}])
    ok("all three are on their way", way() == 3, way())
    first = actions.add_manual(conn, a, from_order=True)
    ok("one came in, two to come", (came(), way(), first["order_id"], first["price"]) == (1, 2, oid, 20), (came(), way(), first["order_id"], first["price"]))
    shown = [x for x in shoplist.arrived(conn, settings.load(), shoplist.noted(conn, settings.load())) if x["order"] == oid]
    ok("the one that came is shown with its place", [x["slots"] for x in shown] == [[first["slot_id"]]], shown)
    orderbook.delete_order(conn, oid)
    ok("the older one is not noted as part of the deleted order", conn.execute("SELECT order_id FROM spools WHERE id = ?", (early,)).fetchone()[0] is None)

    # noted later with the day it was placed: spools since that day without an order are still its own
    shoplist.toggle_noted(conn, a, True, 1)
    oid = orderbook.record_order(conn, [{"id": a, "qty": 1, "total": 20}])["id"]
    settings.save({"orders": [{**o, "date": "2026-01-02"} for o in settings.load()["orders"]]})
    ok("an order from before keeps finding its spools", came() == 1, came())
done()
