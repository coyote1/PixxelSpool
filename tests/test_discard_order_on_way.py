"""Scanning a delivery, storing it and then "Discard the scans": the order is on its way again as before, also when a page has looked at
the shopping list in between (the order was complete then and had left it). Scanned again, the spool gets its price from the order."""
from helper import Client, begin, done, ok

begin()
from filament_tool import db, settings
from filament_tool.main import app

c = Client(app)
A, B = [dict(r) for r in db.connect().execute("SELECT id, variant_id FROM products WHERE variant_id IS NOT NULL AND sold_as IS NULL ORDER BY id LIMIT 2")]


def order(p, qty):
    c.post("/api/shoplist", json={"product_id": p["id"], "on": True, "qty": qty})
    return c.post("/api/orders", json={"items": [{"id": p["id"], "qty": qty, "total": 15 * qty, "refill": False}], "shipping": 0, "credits_used": 0,
                                       "credits_earned": 50}).json()["order"]["id"]


def scan(p, *nums):
    c.post("/api/batch/start")
    for n in nums:
        c.post("/api/simulate", json={"uid": f"AABBCC0{n}", "tray_uid": f"{n + 1:032X}", "variant_id": p["variant_id"], "color_rgba": "FF0000FF"})
    items = c.post("/api/batch/finish", json={"reserve": True, "from_order": True}).json()["items"]
    c.get("/api/insights")          # an open page looks at the shopping list
    return [x["spool"]["tray_uid"] for x in items]


on_way = lambda: {(p["id"], p["order"]): (p["qty"], p["price"], (p.get("parcel") or {}).get("tracking")) for p in c.get("/api/insights").json()["shopping"]["noted"] if p["state"] == "ordered"}
of = lambda oid: next(o for o in settings.load()["orders"] if o["id"] == oid)

a = order(A, 3)
c.post("/api/parcels", json={"order": a, "ids": [A["id"]], "carrier": "dhl", "tracking": "123"})
before = on_way()
ok("ordered: three on their way in a parcel", before == {(A["id"], a): (3, 15.0, "123")}, before)
t = scan(A, 0, 1, 2)
ok("all scanned and stored: nothing on its way", on_way() == {} and of(a).get("credits_due"), (on_way(), of(a)))
c.post("/api/batch/discard", json={"tags": t})
ok("discarded: on their way again, as before", on_way() == before, (on_way(), before))
ok("... and the credits of the order do not count down", not of(a).get("credits_due"), of(a))

t = scan(A, 0)
ok("one came in", on_way()[(A["id"], a)][0] == 2, on_way())
t = scan(A, 1, 2)
c.post("/api/shoplist", json={"product_id": A["id"], "on": True, "qty": 1})          # noted again
c.post("/api/batch/discard", json={"tags": t})
ok("the last two discarded: only those two, the color noted again stays noted", on_way()[(A["id"], a)][0] == 2
   and [p["qty"] for p in c.get("/api/insights").json()["shopping"]["noted"] if p["state"] != "ordered"] == [1], on_way())
scan(A, 1)
s = [dict(r) for r in db.connect().execute("SELECT price, order_id FROM spools ORDER BY id")]
ok("scanned again: price and order as before", s == [{"price": 15.0, "order_id": a}] * 2 and on_way()[(A["id"], a)][0] == 1, s)

b = order(B, 1)
t = scan(B, 5)
c.delete(f"/api/orders/{b}")
c.post("/api/batch/discard", json={"tags": t})
ok("the order was deleted since: nothing comes back", (B["id"], b) not in on_way(), on_way())
done()
