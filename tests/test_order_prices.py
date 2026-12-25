"""Orders after they were edited: every spool costs what was paid for it, and the order waits for as many as were ordered."""
from helper import Client, begin, clear, done, ok
from filament_tool import db, main, settings

begin()
c = Client(main.app)
db.backup = lambda *a, **k: None


def rows(sql, *a):
    with db.session() as conn:
        return [tuple(r) for r in conn.execute(sql, a).fetchall()]


def add(ordered=True):
    """ordered: True or False as the user said, None: PixxelSpool did not ask (nothing was on order)"""
    return c.post("/api/spools/manual", json={"product_id": 1, "reserve": True, **({} if ordered is None else {"from_order": ordered})}).json()["id"]


def note(qty):
    c.post("/api/shoplist", json={"product_id": 1, "on": True, "qty": qty})


def open_():
    return [(e["qty"], e.get("price")) for e in settings.load()["shop_list"]]


# the same color as spool and as refill: 20 + 3 x 16
note(4)
LINES = [{"id": 1, "qty": 1, "total": 20, "refill": False}, {"id": 1, "qty": 3, "total": 48, "refill": True}]
o = c.post("/api/orders", json={"items": LINES}).json()["order"]
ok("ordered: the average", open_() == [(4, 17.0)], open_())
r = c.patch(f"/api/orders/{o['id']}", json={"items": LINES, "credits_earned": 100})
ok("only credits added: the same price", r.status_code == 200 and open_() == [(4, 17.0)], (r.text[:200], open_()))
for _ in range(4):
    add()
ok("all arrived: what was paid", rows("SELECT SUM(price) FROM spools") == [(68.0,)], rows("SELECT price FROM spools"))
c.patch(f"/api/orders/{o['id']}", json={"items": LINES, "shipping": 4})
ok("shipping added later: also", rows("SELECT ROUND(SUM(price), 2) FROM spools") == [(72.0,)], rows("SELECT price FROM spools"))

# the delivery is put away first, the order written down after it on the same day: its spools count
clear()
settings.save({"shop_list": [], "orders": []})
add(None)
note(1)
o = c.post("/api/orders", json={"items": [{"id": 1, "qty": 1, "total": 20}], "shipping": 0}).json()["order"]
c.patch(f"/api/orders/{o['id']}", json={"shipping": 5})
ok("recorded after the delivery: the price of the order", rows("SELECT price FROM spools") == [(25.0,)], rows("SELECT price FROM spools"))

# a spool added by mistake before the order is deleted: the order does not wait for one more
clear()
settings.save({"shop_list": [], "orders": []})
note(1)
wrong = add(False)
c.post("/api/orders", json={"items": [{"id": 1, "qty": 1, "total": 20}]})
c.delete(f"/api/spools/{wrong}")
left = [(p["qty"], p.get("got")) for p in c.get("/api/insights").json()["shopping"]["noted"]]
ok("still one to come", left and left[0][0] - (left[0][1] or 0) == 1 or left == [(1, None)], left)
add()
ok("and then none", not [p for p in c.get("/api/insights").json()["shopping"]["noted"] if p["id"] == 1], c.get("/api/insights").json()["shopping"]["noted"])
done()
