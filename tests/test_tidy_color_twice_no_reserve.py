"""A color twice in a storage with one spool per color (several per color was switched off) and no reserve: tidying up still works."""
from helper import Client, begin, done, ok
from filament_tool import db, main, settings

begin()
c = Client(main.app)
one = {**settings.load()["cabinets"][0], "rows": 3, "per_row": 4, "multi": False}
r = c.post("/api/layout", json={"cabinets": [one], "reserves": []})
ok("one storage, no reserve", r.status_code == 200 and r.json()["ok"], r.text[:200])

for how in ("by=line", "by=color", "by=line&reserve=1", "by=line&keep=1"):
    with db.session(write=True) as conn:
        conn.execute("DELETE FROM events")
        conn.execute("DELETE FROM spools")
        pids = [x[0] for x in conn.execute("SELECT MIN(id) FROM products WHERE bambu_no IS NOT NULL GROUP BY line_id LIMIT 3")]
        slots = [x[0] for x in conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY row, pos")]
        ids = [conn.execute("INSERT INTO spools (product_id, status, slot_id, in_cabinet) VALUES (?, 'stored', ?, 1)", (pids[p], slots[n])).lastrowid
               for p, n in ((0, 8), (0, 10), (2, 5), (1, 7))]
    steps = c.get("/api/tidy?" + how).json()["steps"]
    r = c.post("/api/spools/moves", json={"moves": [{"id": s["spool"]["id"], **({"hold": True} if s.get("hold") else {"slot_id": s["to"]})} for s in steps]}) if steps else None
    ok(f"{how}: the plan can be carried out", r is not None and r.status_code == 200, r.text[:200] if r else "no steps")
    with db.session() as conn:
        at = dict(conn.execute("SELECT id, slot_id FROM spools WHERE in_cabinet = 1").fetchall())
    ok("  the two stay, the others are tidied up", at.get(ids[0]) == slots[8] and at.get(ids[1]) == slots[10] and len(set(at.values())) == 4
       and {at[ids[2]], at[ids[3]]} == {slots[0], slots[1]}, at)
    ok("  nothing left to do", c.get("/api/tidy?" + how).json()["steps"] == [])
done()
