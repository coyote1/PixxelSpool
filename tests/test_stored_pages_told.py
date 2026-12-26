"""A spool of a delivery stored by its scan: the open pages are told once it is in the database. Told a moment before, they loaded the
storage without it and went on showing its slot as free."""
from helper import Client, begin, done, ok

begin(update_check=False)
from filament_tool import db, main
from filament_tool.api import spools as api


def count() -> int:
    with db.session() as conn:
        return conn.execute("SELECT COUNT(*) n FROM spools WHERE tray_uid IS NOT NULL").fetchone()["n"]


with db.session() as conn:
    product, variant = conn.execute("SELECT id, variant_id FROM products WHERE variant_id IS NOT NULL ORDER BY id LIMIT 1").fetchone()
told, web = [], Client(main.app)
api.broadcast = lambda msg: told.append((msg["type"], count()))
tag = lambda n: {"tray_uid": f"{n:032X}", "uid": f"{n:016X}", "variant_id": variant, "color_rgba": "FF0000FF", "weight_g": 1000}
r = web.post("/api/spools", json={"tag": tag(1), "product_id": product, "auto": "slot"})
ok("stored by the scan: told with the spool in its slot", r.status_code == 200 and told == [("changed", 1)], (told, r.json()))
told.clear()
web.post("/api/spools", json={"tag": tag(1), "product_id": product, "auto": "slot"})
ok("scanned once more: nothing new", count() == 1 and told == [], told)
r = web.post("/api/spools/manual", json={"product_id": product})
told.clear()
r = web.post("/api/spools", json={"tag": tag(2), "product_id": product, "link": True})
ok("linked with the spool that was entered by hand: the same", r.status_code == 200 and r.json().get("linked") and told == [("changed", 2)], (told, r.json()))
done()
