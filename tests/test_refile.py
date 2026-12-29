"""Correcting the filament of a spool from its card (refile.py): what changes, and above all what does not."""
from helper import Client, begin, done, ok
from filament_tool import db, main, settings

begin()
settings.save({"setup_done": True})
c = Client(main.app)
line = lambda **k: c.post("/api/brands/line", json=k).json()["id"]
color = lambda lid, name, **k: c.post("/api/brands/color", json={"line_id": lid, "name": name, **k}).json()["id"]
fix = lambda sid, **k: c.post(f"/api/spools/{sid}/filament", json=k)
spool = lambda sid: c.get(f"/api/spools/{sid}").json()


def sql(q, *a):
    with db.session(write=True) as conn:
        return [dict(r) for r in conn.execute(q, a).fetchall()]


sql("DELETE FROM spools")
slots = [r["id"] for r in sql("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY cabinet, row, pos LIMIT 12")]
n = 0


def add(pid, **k):
    global n
    n += 1
    v = {"id": n, "product_id": pid, "slot_id": slots[n - 1], "in_cabinet": 1, **k}
    sql(f"INSERT INTO spools ({', '.join(v)}) VALUES ({', '.join('?' * len(v))})", *v.values())
    return n


lines = lambda: {r["name"] for r in sql("SELECT name FROM lines WHERE brand IS NOT NULL")}
SILK = {"brand": "Sunlu", "material": "PLA", "extra": "Silk"}

# PLA instead of PLA Silk, with other real PLA colors in the line
pla = line(brand="Sunlu", material="PLA", net_g=1000, spool_g=180, price="15.99", dry_temp=50, dry_hours=8)
red, blue = color(pla, "Red", hex="#FF0000", sku="S1"), color(pla, "Blue", hex="#0000FF")
a, b, other = add(red, note="shelf", remain_pct=60, weighed=1, price=12.5, tray_uid="NFC-04A1B2C3"), add(red), add(blue)
was = spool(a)
r = fix(a, **SILK, all=True)
now = spool(a)
ok("the material is corrected", r.status_code == 200 and now["line"] == "Sunlu PLA Silk" and now["color_name"] == "Red", r.text)
ok("for every spool of it", spool(b)["line"] == "Sunlu PLA Silk")
ok("the other colors of the line stay", spool(other)["line"] == "Sunlu PLA" and lines() == {"Sunlu PLA", "Sunlu PLA Silk"}, lines())
ok("the spool stays as it is", all(now[k] == was[k] for k in ("id", "slot_id", "remain_pct", "price", "note", "tray_uid", "hex", "sku", "created_at", "weighed")), now)
ok("the new line has the values of the old one", all(now[k] == was[k] for k in ("spool_g", "net_g", "line_price", "dry_temp", "dry_hours")), now)
ok("it is in the history", sql("SELECT detail FROM events WHERE spool_id = ? AND action = 'refiled'", b) == [{"detail": "Sunlu PLA Red -> Sunlu PLA Silk Red"}])

# only one of two, into a line that is there already
r = fix(b, name="Green", hex="#00FF00")
ok("only this spool", spool(b)["color_name"] == "Green" and spool(b)["hex"] == "#00FF00" and spool(a)["color_name"] == "Red" and spool(a)["hex"] == "#FF0000", r.text)
r = fix(b, brand="Sunlu", material="PLA", extra="", name="blue")
ok("a color that is there already takes the spool", spool(b)["product_id"] == blue and spool(b)["hex"] == "#0000FF", r.text)
ok("the color nobody needs any more goes", not sql("SELECT 1 FROM products WHERE color_name = 'Green'"))

# two spools, one color name, two shades
r = fix(b, hex="#0000AA")
ok("the same name twice is refused", r.status_code == 409 and spool(other)["hex"] == "#0000FF" and spool(b)["hex"] == "#0000FF", r.text)
ok("for all of them it is fine", fix(b, hex="#0000AA", all=True).status_code == 200 and spool(other)["hex"] == "#0000AA")
ok("nothing changed is fine, too", fix(b).status_code == 200)

# a mistyped brand, nothing else in the line: no leftovers
typo = add(color(line(brand="Sumlu", material="PETG", shop_url="https://example.com", look="plain"), "Grey", hex="#888888"))
lid = spool(typo)["line_id"]
ok("alone in its line, the line is renamed", fix(typo, brand="Sunlu", material="PETG", extra="").status_code == 200 and spool(typo)["line_id"] == lid
   and spool(typo)["shop_url"] == "https://example.com" and "Sumlu PETG" not in lines(), lines())
typo2 = add(color(line(brand="Sumlu", material="PETG"), "Black"))
fix(typo2, brand="Sunlu", material="PETG", extra="")
ok("into the right one, and the mistyped one goes", spool(typo2)["line_id"] == lid and "Sumlu PETG" not in lines(), lines())

# another material dries in another way; another full weight keeps the grams
fix(other, brand="Sunlu", material="ABS", extra="", all=False)
ok("drying is not taken over for another material", spool(other)["line"] == "Sunlu ABS" and spool(other)["dry_temp"] is None and spool(other)["net_g"] == 1000, spool(other))
small = line(brand="Sunlu", material="TPU", net_g=500)
sql("UPDATE spools SET weighed = 1, remain_pct = 30 WHERE id = ?", other)
fix(other, brand="Sunlu", material="TPU", extra="")
ok("300 g stay 300 g", spool(other)["remain_pct"] == 60 and spool(other)["line_id"] == small, spool(other))

# what is refused
ok("without a brand", fix(a, brand=" ", material="PLA", extra="").status_code == 409)
ok("Bambu Lab as an own brand", fix(a, brand="Bambu Lab", material="PLA", extra="").status_code == 409)
ok("an unknown color", fix(a, product_id=999999).status_code == 409 and fix(a, product_id="x").status_code == 409)
ok("no name", fix(a, name="  ").status_code == 409)
ok("nothing half done", spool(a)["line"] == "Sunlu PLA Silk" and spool(a)["color_name"] == "Red")

# Bambu Lab: the catalog stays, a spool without a chip can be another one
basic = [r["id"] for r in sql("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = 'PLA Basic' ORDER BY p.id LIMIT 2")]
bam, chip = add(basic[0]), add(basic[0], tray_uid="0123456789ABCDEF0123456789ABCDEF")
sql("INSERT OR REPLACE INTO slot_locks SELECT cabinet, row, pos, ?, NULL, 0 FROM slots WHERE id = ?", basic[0], spool(bam)["slot_id"])
ok("the catalog cannot be changed", fix(bam, name="Mine", all=True).status_code == 409)
ok("another color of it", fix(bam, product_id=basic[1]).status_code == 200 and spool(bam)["product_id"] == basic[1] and spool(chip)["product_id"] == basic[0])
ok("its slot is kept for the right color", sql("SELECT k.product_id FROM slot_locks k JOIN slots s USING (cabinet, row, pos) WHERE s.id = ?", spool(bam)["slot_id"]) == [{"product_id": basic[1]}])
ok("with a chip it is refused", fix(chip, product_id=basic[1]).status_code == 409 and spool(chip)["product_id"] == basic[0])
ok("the catalog color is still there", len(sql("SELECT 1 FROM products WHERE id = ?", basic[0])) == 1)

# a spool that came with an order: the order knows the right color, nothing is on its way for ever
settings.save({"orders": [{"id": "o1", "date": "2026-12-01", "items": [{"id": basic[0], "name": "PLA Basic X", "qty": 3, "total": 60.0, "refill": False}]}],
               "shop_list": [{"id": basic[0], "since": "2026-12-01 10:00:00", "qty": 3, "state": "ordered", "order": "o1"}]})
o1, o2 = add(basic[0], order_id="o1"), add(basic[0], order_id="o1")
fix(o1, product_id=basic[1])
st = settings.load()
ok("the order", [(i["id"], i["qty"], i["total"]) for i in st["orders"][0]["items"]] == [(basic[0], 2, 40.0), (basic[1], 1, 20.0)], st["orders"])
ok("two still count", [(e["id"], e["qty"]) for e in st["shop_list"]] == [(basic[0], 2)], st["shop_list"])
fix(o2, product_id=basic[1])
st = settings.load()
ok("the second joins the first", [(i["id"], i["qty"], i["total"]) for i in st["orders"][0]["items"]] == [(basic[0], 1, 20.0), (basic[1], 2, 40.0)], st["orders"])
done()
