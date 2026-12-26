"""Prices outside the euro: in won, yen or forint a spool costs thousands, and the own currency can be typed with the amount."""
import json
from helper import Client, begin, done, ok, print_file

from filament_tool import archive, main, settings

begin(archive=True)
c = Client(main.app)
sid = c.post("/api/spools/manual", json={"product_id": 1, "reserve": True}).json()["id"]


def price(cur, typed):
    c.put("/api/settings", json={"currency": cur})
    r = c.post(f"/api/spools/{sid}/price", json={"price": typed})
    return r.json().get("price") if r.status_code == 200 else r.json()


for cur, typed, want in (("₩", "29,000", 29000), ("Ft", "12 990", 12990), ("¥", "¥3,200", 3200), ("zł", "89,90 zł", 89.9), ("kr", "kr. 249", 249),
                         ("kr", "249,50 kr", 249.5), ("CA$", "CA$ 24.99", 24.99), ("MX$", "1,399.00 MX$", 1399), ("Kč", "1 234,50 Kč", 1234.5),
                         ("R", "R 349.99", 349.99), ("$", "$.50", .5), ("CHF", "CHF 21.50", 21.5), ("€", "1.234,50 €", 1234.5)):
    got = price(cur, typed)
    ok(f"{typed} is {want}", got == want, got)
ok("in euro a price of 29000 stays a typing error", price("€", "29000") == {"error": "Value out of range"})
ok("letters are no price", "error" in price("zł", "zł") and "error" in price("zł", "12a zł"))
c.put("/api/settings", json={"currency": "₩", "budget": 250000})
ok("a budget in won", settings.load()["budget"] == 250000, settings.load()["budget"])
kept = lambda grams: archive.meta(archive.keep(print_file(((1, "PLA", "00AE42", grams),), files={
    "Metadata/project_settings.config": json.dumps({"filament_cost": ["25000"]})}).getvalue(), f"Vase {grams}.gcode.3mf"))["plates"][0]["filaments"][0].get("cost_kg")
ok("the price of a kilo set in the slicer, in won", kept(42) == 25000, kept(42))
c.put("/api/settings", json={"currency": "€", "budget": 250000})
ok("a budget in euro ends at 100000", settings.load()["budget"] == 100000)
ok("25000 € for a kilo is none", kept(43) is None, kept(43))

# an order of some spools comes to more than ten million
from filament_tool import db
settings.save({"currency": "Rp"})
for i in (1, 2, 3):
    c.post("/api/shoplist", json={"product_id": i, "on": True, "qty": 12})
r = c.post("/api/orders", json={"items": [{"id": i, "qty": 12, "total": 3900000} for i in (1, 2, 3)]})
sums = lambda: [(o.get("subtotal"), o.get("total")) for o in settings.load()["orders"]]
ok("an order of 11.7 million rupiah keeps its sum", sums() == [(11700000, 11700000)], (r.text[:200], sums()))
r = c.post("/api/backups/restore", json={"name": str(db.backup("test", series=False).relative_to(db.DATA_DIR))})
ok("also in a restored backup", r.status_code == 200 and sums() == [(11700000, 11700000)], sums())
done()
