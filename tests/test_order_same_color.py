"""One color twice in an order (with spool and as refill): the shopping list waits for all of them."""
from helper import done, ok

from filament_tool import db, orderbook, settings

db.init()
with db.session(write=True) as conn:
    a, b = (r["id"] for r in conn.execute("SELECT id FROM products ORDER BY id LIMIT 2"))
    settings.save({"shop_list": [{"id": a, "qty": 0, "since": "2026-12-01 10:00:00"}, {"id": b, "qty": 0, "since": "2026-12-01 10:00:00"}]})
    order = orderbook.record_order(conn, [{"id": a, "qty": 1, "total": 20, "refill": False}, {"id": a, "qty": 3, "total": 48, "refill": True},
                                          {"id": b, "qty": 2, "total": 30, "refill": True}])
lst = {e["id"]: e for e in settings.load()["shop_list"]}
ok("the order keeps both lines", [(i["id"], i["qty"], i["refill"]) for i in order["items"]] == [(a, 1, False), (a, 3, True), (b, 2, True)], order["items"])
ok("the list waits for all four", lst[a]["qty"] == 4 and lst[a]["state"] == "ordered", lst[a])
ok("their price is the average", abs(lst[a]["price"] - 17) < 0.01, lst[a])
ok("not all of them are refills", not lst[a].get("refill"), lst[a])
ok("a color with one line as before", (lst[b]["qty"], lst[b]["price"], lst[b].get("refill")) == (2, 15, True), lst[b])
done()
