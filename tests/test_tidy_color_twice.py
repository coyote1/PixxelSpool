"""Tidying up while a color lies in two storages (several per color was switched off in one of them): every plan can be carried out."""
from helper import Client, begin, done, ok
from filament_tool import db, main, settings

begin()
c = Client(main.app)
one = {**settings.load()["cabinets"][0], "rows": 2, "per_row": 6}
r = c.post("/api/layout", json={"cabinets": [one, {**one, "key": "", "code": "ZZ", "name": "Second", "multi": True}]})
ok("two storages", r.status_code == 200 and r.json()["ok"], r.text[:200])
A, B = (x["key"] for x in settings.load()["cabinets"])


def lay(lock=None) -> dict:
    """The first color in both storages, others around them; the plan has to move something. {spool id: storage}"""
    with db.session(write=True) as conn:
        for t in ("events", "spools", "slot_locks"):
            conn.execute(f"DELETE FROM {t}")
        pids = [x[0] for x in conn.execute("SELECT MIN(id) FROM products WHERE bambu_no IS NOT NULL GROUP BY line_id LIMIT 4")]
        out = {}
        for key, cols in ((A, (3, 1, 0)), (B, (2, 0))):
            slots = [x[0] for x in conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' AND cabinet = ? ORDER BY row, pos", (key,))]
            for n, i in enumerate(cols):
                sl = slots[2 * n + 3]
                sid = conn.execute("INSERT INTO spools (product_id, status, slot_id, in_cabinet) VALUES (?, 'stored', ?, 1)", (pids[i], sl)).lastrowid
                out[sid] = key
                if lock == key and i == 0:
                    conn.execute("INSERT INTO slot_locks SELECT cabinet, row, pos, ?, NULL, 0 FROM slots WHERE id = ?", (pids[0], sl))
        return out


def carry_out(cab: str) -> tuple:
    steps = c.get(f"/api/tidy?cab={cab}").json()["steps"]
    if not steps:
        return False, "no steps"
    r = c.post("/api/spools/moves", json={"moves": [{"id": s["spool"]["id"], **({"hold": True} if s.get("hold") else {"slot_id": s["to"]})} for s in steps]})
    return r.status_code == 200, r.text[:200]


lay()
cabs = settings.load()["cabinets"]
r = c.post("/api/layout", json={"cabinets": [{**x, "multi": False} for x in cabs]})
ok("one per color again", r.status_code == 200, r.text[:200])
for name, cab in (("the first storage", A), ("the second", B), ("both", "")):
    for lock in (None, A, B):
        lay(lock)
        good, got = carry_out(cab)
        ok(f"{name}, " + ("nothing locked" if not lock else f"locked in {'the first' if lock == A else 'the second'}"), good, got)
        with db.session() as conn:
            n = conn.execute("SELECT COUNT(*) FROM spools WHERE product_id = (SELECT MIN(product_id) FROM spools) AND in_cabinet = 1").fetchone()[0]
        ok("  no spool is lost", conn is not None and n >= 1, n)
done()
