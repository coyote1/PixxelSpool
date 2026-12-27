"""The price of several spools is set and undone: a spool that got another price or drying day in between keeps it, and one moved to another
reserve stays there."""
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main

begin(update_check=False)
web = Client(main.app)
get = lambda i, k: db.connect().execute(f"SELECT {k} FROM spools WHERE id = ?", (i,)).fetchone()[0]
a, b = new_spool(price=15), new_spool(price=16)


def undo(r) -> dict:
    return web.post("/api/spools/bulk/undo", json={"token": r.json()["undo_token"]}).json()


r = web.post("/api/spools/bulk", json={"ids": [a, b], "action": "price", "price": "20"})
ok("set", (get(a, "price"), get(b, "price")) == (20, 20), r.text)
web.post(f"/api/spools/{b}/price", json={"price": "33"})
ok("changed on another device", get(b, "price") == 33)
u = undo(r)
ok("undone, not the later price", (get(a, "price"), get(b, "price")) == (15, 33), u)
ok("and said so", u["done"] == 1 and [x["id"] for x in u["skipped"]] == [b], u)

for i in (a, b):
    with db.session(write=True) as c:
        c.execute("UPDATE spools SET opened_at = '2026-01-01', dried_at = '2026-02-01' WHERE id = ?", (i,))
r = web.post("/api/spools/bulk", json={"ids": [a, b], "action": "dried"})
with db.session(write=True) as c:
    c.execute("UPDATE spools SET dried_at = '2026-03-01' WHERE id = ?", (b,))
u = undo(r)
ok("the same with the drying day", (get(a, "dried_at"), get(b, "dried_at")) == ("2026-02-01", "2026-03-01") and u["done"] == 1, u)

cab = [r[0] for r in db.connect().execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY id LIMIT 2")]
with db.session(write=True) as c:
    c.execute("INSERT INTO slots (id, cabinet, kind, row, pos) VALUES ('X-1', 'X', 'overflow', 1, 1)")
    c.execute("UPDATE spools SET product_id = (SELECT id FROM products WHERE id != (SELECT product_id FROM spools WHERE id = ?) LIMIT 1) WHERE id = ?", (a, b))
    c.execute("UPDATE spools SET slot_id = NULL, in_cabinet = 0")
    for i, s in zip((a, b), cab):
        c.execute("UPDATE spools SET slot_id = ?, in_cabinet = 1 WHERE id = ?", (s, i))
r = web.post("/api/spools/bulk", json={"ids": [a, b], "action": "reserve"})
ok("both to the reserve", r.json()["done"] == 2 and get(a, "slot_id") not in cab and get(b, "slot_id") not in cab, r.text)
with db.session(write=True) as c:
    c.execute("UPDATE spools SET slot_id = 'X-1' WHERE id = ?", (b,))
u = undo(r)
ok("put into another reserve on another device: it stays there", (get(a, "slot_id"), get(b, "slot_id")) == (cab[0], "X-1") and u["done"] == 1 and [x["id"] for x in u["skipped"]] == [b], u)

r = web.post("/api/spools/bulk", json={"ids": [a, b], "action": "price", "price": ""})
ok("price taken away and back", (get(a, "price"), get(b, "price")) == (None, None) and undo(r)["done"] == 2 and (get(a, "price"), get(b, "price")) == (15, 33), r.text)
done()
