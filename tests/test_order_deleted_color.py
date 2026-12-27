"""An own color without spools is deleted, and it is on a recorded order: correcting that order leaves its line and its price alone."""
from helper import Client, begin, done, ok
from filament_tool import db, main, settings

begin()
web = Client(main.app)
a = db.connect().execute("SELECT id FROM products WHERE sold_as IS NULL OR sold_as = '' LIMIT 1").fetchone()[0]
line = web.post("/api/brands/line", json={"brand": "Test", "material": "PLA", "spool_g": 200, "net_g": 1000, "price": 15}).json()["id"]
own = web.post("/api/brands/color", json={"line_id": line, "name": "Green", "hex": "#22aa22"}).json()["id"]
for p in (a, own):
    web.post("/api/shoplist", json={"product_id": p, "on": True, "qty": 1})
oid = web.post("/api/orders", json={"items": [{"id": a, "qty": 1, "total": 20}, {"id": own, "qty": 1, "total": 12}], "shipping": 4}).json()["order"]["id"]
web.delete(f"/api/brands/color/{own}")
opened = web.get(f"/api/orders/{oid}/lines").json()
ok("the window names what it cannot show", [x["id"] for x in opened["lines"]] == [a] and [(x["qty"], x["total"]) for x in opened["extra"]] == [(1, 12)], opened["extra"])
r = web.patch(f"/api/orders/{oid}", json={"items": [{"id": a, "qty": 2, "total": 40, "refill": False}], "was": opened["lines"]})
o = settings.load()["orders"][0]
ok("the other color becomes two", r.status_code == 200 and [(i["id"], i["qty"]) for i in o["items"]] == [(a, 2), (own, 1)], r.text)
ok("its price still counts", o["subtotal"] == 52 and o["total"] == 56 and web.get("/api/orders").json()["budget"]["spent"] == 56, o)
ok("it does not come back to the shopping list", [x["id"] for x in web.get("/api/insights").json()["shopping"]["noted"]] == [a] and [e["id"] for e in settings.load()["shop_list"]] == [a], settings.load()["shop_list"])
r = web.patch(f"/api/orders/{oid}", json={"shipping": "0"})
ok("only the shipping", r.status_code == 200 and r.json()["order"]["total"] == 52, r.text)

# a purchase from another shop: the color keeps its name there
own = web.post("/api/brands/color", json={"line_id": line, "name": "Red", "hex": "#aa2222"}).json()["id"]
sid = web.post("/api/spools/manual", json={"product_id": own}).json()["id"]
buy = {"shop": "Shop", "date": "2026-01-05", "shipping": 0, "goods_lines": []}
first = web.post("/api/orders/shop", json={**buy, "lines": [{"id": own, "total": 15, "spools": [sid]}]}).json()
web.delete(f"/api/spools/{sid}")
web.delete(f"/api/brands/color/{own}")
r = web.post("/api/orders/shop", json={**buy, "edit": first["id"], "shipping": 3, "lines": [{"id": own, "total": 15, "spools": [], "missing": 1}]}).json()
ok("the purchase keeps the name of the color", r["total"] == 18 and r["items"][0]["name"] == first["items"][0]["name"], r)
done()
