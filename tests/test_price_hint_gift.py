"""A spool the store gave away does not make the next one free: the price suggested for its line is the last one really paid."""
from helper import Client, begin, done, ok
from filament_tool import brands, db, main, settings

begin()
c = Client(main.app)
db.backup = lambda *a, **k: None
with db.session() as conn:
    pid = conn.execute("SELECT id FROM products WHERE line_id = (SELECT id FROM lines WHERE name = 'PLA Basic') AND COALESCE(sold_as, '') = '' LIMIT 1").fetchone()[0]


def order(items):
    settings.save({"shop_list": [], "orders": settings.load().get("orders") or []})
    c.post("/api/shoplist", json={"product_id": pid, "on": True, "qty": 1})
    r = c.post("/api/orders", json={"items": items})
    ok("recorded", r.status_code == 200, r.text[:200])


def hint():
    c.post("/api/shoplist", json={"product_id": pid, "on": True, "qty": 1})
    p = next(p for p in c.get("/api/insights").json()["shopping"]["noted"] if p["id"] == pid and p["state"] != "ordered")
    return p["price_hint"], p["price_hint_refill"]


order([{"id": pid, "qty": 2, "total": 38, "refill": False}])
order([{"id": pid, "qty": 2, "total": 30, "refill": True}, {"id": pid, "qty": 1, "total": 0, "refill": True}])
ok("the shopping list suggests what was paid", hint() == (19, 15), hint())
settings.save({"shop_list": [], "orders": []})
for price in (17, 0):
    c.post("/api/spools/manual", json={"product_id": pid, "reserve": True, "price": price})
with db.session() as conn:
    ok("adding a spool by hand too", brands.last_price(conn, pid) == 17, brands.last_price(conn, pid))
done()
