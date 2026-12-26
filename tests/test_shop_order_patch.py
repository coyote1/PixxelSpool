"""Shipping of a purchase from another shop corrected through the API: what else was bought (no filament) stays in its sum."""
from datetime import date

from helper import Client, begin, done, ok
from filament_tool import db, main, settings

begin()
c = Client(main.app)
db.backup = lambda *a, **k: None
s = c.post("/api/spools/manual", json={"product_id": 1, "reserve": True}).json()["id"]
r = c.post("/api/orders/shop", json={"shop": "Shop", "date": date.today().isoformat(), "shipping": 5, "lines": [{"id": 1, "total": 40, "spools": [s]}],
                                     "goods_lines": [{"name": "Glue", "qty": 1, "total": 10}]})
ok("recorded", r.status_code == 200, r.text[:200])


def state():
    with db.session() as conn:
        o = settings.load()["orders"][0]
        return o["subtotal"], o["total"], conn.execute("SELECT price FROM spools").fetchone()[0]


ok("filament, glue and shipping", state() == (50, 55, 44), state())
r = c.patch(f"/api/orders/{r.json()['id']}", json={"shipping": 10})
ok("the glue is still in the sum and bears its share of the shipping", r.status_code == 200 and state() == (50, 60, 48), state())
done()
