"""A used-up color taken off the shopping list stays off it when the sticker of its empty spool goes onto a spool of another color."""
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main, settings, shoplist

begin(update_check=False)
web = Client(main.app)
UID = "04A1B2C3D4E5F6"
with db.session() as c:
    red, blue = [r[0] for r in c.execute("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name LIKE 'PLA%' LIMIT 2")]


def used_up() -> dict:
    with db.session() as c:
        return {p["id"]: p["emptied"] for p in shoplist.shopping(c, settings.load())["used_up"]}


i = new_spool(red, tray_uid="NFC-" + UID, tag_uid=UID)
web.post(f"/api/spools/{i}/empty")
with db.session(write=True) as c:
    c.execute("UPDATE spools SET updated_at = '2026-01-05 10:00:00' WHERE id = ?", (i,))
ok("used up: on the list", used_up() == {red: "2026-01-05 10:00:00"}, used_up())
settings.save({"used_up_hidden": {str(red): used_up()[red]}})
ok("taken off", used_up() == {})
r = web.post("/api/spools/manual", json={"product_id": blue, "sticker": {"uid": UID, "from": i}})
ok("its sticker is on another color", r.status_code == 200 and r.json()["tray_uid"] == "NFC-" + UID, r.text)
ok("still off the list", used_up() == {}, used_up())
j = new_spool(red)
web.post(f"/api/spools/{j}/empty")
ok("used up once more: on the list again", list(used_up()) == [red], used_up())
done()
