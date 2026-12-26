"""Messages, orders and their export name a color as the page does: in German only when German is chosen."""
import io
import zipfile
from helper import Client, begin, done, ok
from filament_tool import db, main, reserves, settings, watcher

begin()
c = Client(main.app)
with db.session() as conn:
    p = dict(conn.execute("SELECT p.*, l.name AS line FROM products p JOIN lines l ON l.id = p.line_id WHERE p.name_de IS NOT NULL AND p.name_en IS NOT NULL "
                          "AND p.name_de != p.name_en ORDER BY p.id LIMIT 1").fetchone())
EN, DE = f"{p['line']} {p['name_en']}", f"{p['line']} {p['name_de']}"


def shown(lang):
    c.put("/api/settings", json={"lang": lang})
    orders = c.get("/api/orders").json()["orders"]
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/orders/export/{orders[0]['date'][:4]}.zip").content))
    return [o["items"][0]["name"] for o in orders], z.read(z.namelist()[-1]).decode("utf-8-sig")


def order():
    """A color can be ordered once it is on the shopping list."""
    c.post("/api/shoplist", json={"product_id": p["id"], "on": True, "qty": 1})
    r = c.post("/api/orders", json={"items": [{"id": p["id"], "qty": 1, "total": 20}]})
    ok("the order is noted", r.status_code == 200, r.text[:200])


c.put("/api/settings", json={"lang": "de"})
order()
names, table = shown("fr")
ok("an order noted in German, read in French: the English name", names == [EN] and EN in table and DE not in table, (names, table))
order()
ok("a new order: the same", shown("nl")[0] == [EN, EN], shown("nl")[0])
names, table = shown("de")
ok("and back in German", names == [DE, DE] and DE in table and EN not in table, (names, table))

sid = c.post("/api/spools/manual", json={"product_id": p["id"], "reserve": True}).json()["id"]
with db.session() as conn:
    conn.execute("UPDATE spools SET remain_pct = 2, status = 'stored', opened_at = '2026-01-01' WHERE id = ?", (sid,))
for lang, want in (("es", EN), ("de", DE)):
    settings.save({"lang": lang})
    ok(f"{lang}: the name in a message", watcher._spool_name(c.get(f"/api/spools/{sid}").json()) == want, watcher._spool_name(c.get(f"/api/spools/{sid}").json()))

# storage full: "… goes into the reserve" names the color that makes room
with db.session(write=True) as conn:
    slot = conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY id LIMIT 1").fetchone()[0]
    conn.execute("UPDATE spools SET slot_id = ?, in_cabinet = 1, received_at = '2024-01-01', created_at = '2024-01-01' WHERE id = ?", (slot, sid))
    conn.execute("DELETE FROM events")
    reserves._rare_reserve = lambda *a: ("X", 30)
    db.takes = db.slot_takes = lambda *a: True
    for lang, want in (("es", EN), ("de", DE)):
        settings.save({"lang": lang})
        got = reserves.rare_swap(conn, p["id"])
        ok(f"{lang}: the color that makes room", got and got["name"] == want, got)
done()
