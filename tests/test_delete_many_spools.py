"""Deleting many spools and the reset look through the prints once, and each print keeps the right colour."""
import json
from helper import begin, clear, done, ok
from filament_tool import actions, db, scanning, stats

begin()
N, M = 300, 1500


def fill():
    clear()
    with db.session(write=True) as c:
        c.execute("DELETE FROM prints_trash")
        ps = [r[0] for r in c.execute("SELECT id FROM products LIMIT 40")]
        c.executemany("INSERT INTO spools (id,product_id,status,weight_g) VALUES (?,?,'stored',1000)",
                      [(i, ps[i % 40]) for i in range(1, N + 1)])
        c.executemany("INSERT INTO prints (id,task,name,state,grams,detail) VALUES (?,?,'x','finish',60,?)",
                      [(n, f"d{n}", json.dumps([{"slot": "S", "spool_id": n % N + 1, "grams": 30, "cost": 1},
                                                {"slot": None, "spool_id": (n * 7) % N + 1, "grams": 30}]))
                       for n in range(1, M + 1)])
        for n in (1, 9, 10, 11):
            stats.delete_print(c, n)
        return {i: ps[i % 40] for i in range(1, N + 1)}


def details(c):
    d = {r[0]: json.loads(r[1]) for r in c.execute("SELECT id,detail FROM prints")}
    d.update({r[0]: json.loads(json.loads(r[1])["detail"]) for r in c.execute("SELECT id,row FROM prints_trash")})
    return d


def wrong(c, of, gone):
    for n, d in details(c).items():
        for x, i in zip(d, (n % N + 1, (n * 7) % N + 1)):
            if (x["spool_id"], x.get("product_id")) != ((None, of[i]) if i in gone else (i, None)):
                return n, x, i
    return None


def scans(f):
    n = [0]
    with db.session(write=True) as c:
        c.set_trace_callback(lambda s: n.__setitem__(0, n[0] + (s.lstrip().upper().startswith("SELECT") and "FROM prints" in s)))
        f(c)
        c.set_trace_callback(None)
    return n[0]


of = fill()
scans(lambda c: actions.delete_spool(c, 1))
with db.session() as c:
    ok("one spool deleted, 10 and 100 stay", wrong(c, of, {1}) is None and len(details(c)) == M, wrong(c, of, {1}))
of = fill()
ids = list(range(1, N, 2))
s = scans(lambda c: actions.bulk(c, [*ids, 99999], "delete"))
with db.session() as c:
    ok("many deleted: right colours",
       wrong(c, of, set(ids)) is None and c.execute("SELECT COUNT(*) FROM spools").fetchone()[0] == N - len(ids),
       wrong(c, of, set(ids)))
ok(f"{len(ids)} spools: prints looked through once", s <= 2, s)
of = fill()
s = scans(scanning.reset_storage)
with db.session() as c:
    ok("reset: right colours", wrong(c, of, set(of)) is None and not c.execute("SELECT 1 FROM spools").fetchone(),
       wrong(c, of, set(of)))
ok("reset: prints looked through once", s <= 2, s)

done()
