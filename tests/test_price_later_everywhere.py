"""A price entered or changed after the print: its cost is the same everywhere at once, not only after a look at the statistics."""
import csv
import io
from datetime import date
from helper import Client, begin, clear, done, new_spool, ok
from filament_tool import db, main, settings, stats
from filament_tool.api import catalog

begin(currency="€")
db.backup = lambda *a, **k: None
c = Client(main.app)
today = date.today().isoformat()


def printed(spool):
    with db.session(write=True) as conn:
        conn.execute("DELETE FROM prints")
        stats.record_print(conn, "t", "Vase", "finish", [{"spool_id": spool, "slot": "A1", "grams": 100}])


def told():
    """The cost in the history, the bar "Today", Home Assistant and the table to download."""
    rows = list(csv.DictReader(io.StringIO(c.get("/api/export/prints.csv").content.decode("utf-8-sig")), delimiter=";" if settings.decimal_sep() == "," else ","))
    return [c.get("/api/prints/list").json()["cost"], c.get("/api/overview").json()["used_today"]["cost"], c.get("/api/ha/state").json()["today"]["cost"],
            float(rows[0]["cost"].replace(",", ".")) if rows[0]["cost"] else None]


def check(name, r, cost):
    ok(name, r.status_code == 200 and told() == [cost] * 4, (r.status_code, r.text[:120], told()))


with db.session(write=True) as conn:
    line = conn.execute("SELECT line_id FROM products WHERE id = 1").fetchone()[0]
    conn.execute("UPDATE lines SET price = NULL WHERE id = ?", (line,))
s = new_spool(1, received_at=today)
printed(s)
ok("no price yet", told() == [None] * 4, told())
check("typed in at the spool", c.post(f"/api/spools/{s}/price", json={"price": 20}), 2.0)
check("changed there", c.post(f"/api/spools/{s}/price", json={"price": 30}), 3.0)
r = c.post("/api/spools/bulk", json={"ids": [s], "action": "price", "price": 40})
check("for several spools", r, 4.0)
check("and taken back", c.post("/api/spools/bulk/undo", json={"token": r.json()["undo_token"]}), 3.0)
check("for a delivery", c.put("/api/deliveries", json={"day": today, "line_id": line, "price": 25}), 2.5)
p = c.get("/api/prints/list").json()["prints"][0]["id"]
c.delete(f"/api/prints/{p}")
c.post(f"/api/spools/{s}/price", json={"price": 26})
check("changed while the print was deleted", c.post(f"/api/prints/{p}/restore"), 2.6)
# the price taken away again: the prints go back to the price of the line (none here), a mistake does not stay in them
check("no price of its own any more", c.post(f"/api/spools/{s}/price", json={"price": ""}), None)
r = c.post("/api/spools/bulk", json={"ids": [s], "action": "price", "price": 199})
check("199 instead of 19.90", r, 19.9)
check("taken back: no price again", c.post("/api/spools/bulk/undo", json={"token": r.json()["undo_token"]}), None)
c.put("/api/deliveries", json={"day": today, "line_id": line, "price": 25})
check("the price of the delivery taken away", c.put("/api/deliveries", json={"day": today, "line_id": line, "price": ""}), None)
o = c.post("/api/orders/shop", json={"shop": "Shop", "date": today, "lines": [{"id": 1, "total": 18, "spools": [s]}]})
check("bought in another shop", o, 1.8)

# a price of the line, for a spool without one of its own
clear()
s = new_spool(1)
printed(s)
events, catalog.broadcast = [], lambda m: events.append((m["type"], told()[1]))
check("price of the line", c.put("/api/prices", json={"items": [{"id": line, "price": 10}]}), 1.0)
ok("the open pages are told, with the new cost there", events == [("changed", 1.0)], events)
c.post(f"/api/spools/{s}/price", json={"price": 50})
check("back to the price of the line", c.post(f"/api/spools/{s}/price", json={"price": ""}), 1.0)
ln = c.post("/api/brands/line", json={"brand": "eSUN", "material": "PLA", "net_g": 1000}).json()
col = c.post("/api/brands/color", json={"line_id": ln["id"], "name": "Red", "hex": "#FF0000"}).json()
printed(new_spool(col["id"]))
check("price of a line of another brand", c.post("/api/brands/line", json={"id": ln["id"], "price": 15}), 1.5)

# an order corrected
clear()
settings.save({"shop_list": [], "orders": []})
c.post("/api/shoplist", json={"product_id": 1, "on": True, "qty": 2})
oid = c.post("/api/orders", json={"items": [{"id": 1, "qty": 2, "total": 40}]}).json()["order"]["id"]
s = c.post("/api/spools/manual", json={"product_id": 1, "reserve": True, "from_order": True}).json()["id"]
printed(s)
ok("the price of the order", told() == [2.0] * 4, told())
check("shipping added to the order", c.patch(f"/api/orders/{oid}", json={"shipping": 5}), 2.25)
check("one more ordered: the shipping is shared by three", c.post("/api/shoplist", json={"product_id": 1, "on": True, "qty": 2, "order": oid}), 2.17)
check("the total of the order emptied: the price of the line", c.patch(f"/api/orders/{oid}", json={"totals": [""], "shipping": 0}), 1.0)
check("and entered once more", c.patch(f"/api/orders/{oid}", json={"totals": [60]}), 2.0)
done()
