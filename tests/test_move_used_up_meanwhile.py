"""A slot is being chosen for a spool, and it is marked as empty on another device: it is not brought back into the stock."""
from helper import ROOT, Client, begin, done, ok
from filament_tool import db, main

begin()
c = Client(main.app)
with db.session(write=True) as conn:
    a, b, to = [r[0] for r in conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY cabinet, row, pos LIMIT 3")]
    pid = conn.execute("SELECT MIN(id) FROM products").fetchone()[0]
    sid = conn.execute("INSERT INTO spools (product_id, status, slot_id, in_cabinet) VALUES (?, 'stored', ?, 1)", (pid, a)).lastrowid
move = lambda **k: c.post(f"/api/spools/{sid}/move", json={"slot_id": to, "manual": True, **k})
now = lambda: (lambda s: (s["status"], s["slot_id"]))(c.get(f"/api/spools/{sid}").json())
c.post(f"/api/spools/{sid}/empty", json={})
r = move(there=True)
ok("used up meanwhile: refused, and it stays empty", r.status_code == 409 and "empty" in r.text and now() == ("empty", None), (r.status_code, r.text[:120], now()))
r = move(there=True, unlock=[to])
ok("the same with a lock lifted in one go", r.status_code == 409 and now() == ("empty", None), (r.status_code, now()))
r = move(back=True)
ok("undo of 'empty' still brings it back", r.status_code == 200 and now() == ("stored", to), (r.text[:120], now()))
c.post(f"/api/spools/{sid}/move", json={"slot_id": b})
r = move(there=True)
ok("one in the storage moves as ever", r.status_code == 200 and now() == ("stored", to), (r.text[:120], now()))
JS = ROOT / "filament_tool" / "static" / "js"
for f in ("spool.js", "sorting.js", "audit.js", "colorcard.js"):
    ok(f"{f} says that it shows the spool in the storage", "there: " in "".join(x for x in (JS / f).read_text(encoding="utf-8").splitlines() if "/move`" in x))
done()
