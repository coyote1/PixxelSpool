"""A spool on the external holder is changed while the print is paused and marked as empty by mistake; the print goes on from
another one. Brought back, it lacks what the print had taken from it until then."""
from helper import done, ok

from filament_tool import actions, db, stats

db.init()
with db.session(write=True) as conn:
    pid = conn.execute("SELECT id FROM products ORDER BY id LIMIT 1").fetchone()["id"]
    state = lambda i: tuple(conn.execute("SELECT status, remain_pct FROM spools WHERE id = ?", (i,)).fetchone())

    def pair():
        got = [actions.add_manual(conn, pid)["id"] for _ in range(2)]
        for i, pct in zip(got, (75, 100)):
            conn.execute("UPDATE spools SET ams_bound = 1, remain_pct = ?, weight_g = 1000 WHERE id = ?", (pct, i))
        return got

    def finish(key, a, b):
        stats.record_print(conn, key, "Tower", "finish", [{"spool_id": a, "slot": "External spool", "grams": 180, "bound": True, "until": "2026-12-31 23:33:33"},
                                                          {"spool_id": b, "slot": "External spool", "grams": 120, "bound": True}])
        return conn.execute("SELECT MAX(id) FROM prints").fetchone()[0]

    a, b = pair()
    actions.mark_empty(conn, a)
    n = finish("k1", a, b)
    ok("still marked as empty", state(a)[0] == "empty" and state(b)[1] == 88, (state(a), state(b)))
    actions.put_back(conn, a)
    ok("brought back: without the 180 g", state(a) == ("stored", 57), state(a))
    stats.set_usage(conn, n, [{"spool_id": a, "grams": 100}, {"spool_id": b, "grams": 200}])
    ok("corrected afterwards", (state(a)[1], state(b)[1]) == (65, 80), (state(a), state(b)))

    a, b = pair()
    actions.mark_empty(conn, a)
    actions.put_back(conn, a)
    finish("k2", a, b)
    ok("brought back before the print ended: the same", state(a) == ("stored", 57), state(a))

    a, b = pair()
    conn.execute("UPDATE spools SET remain_pct = 10 WHERE id = ?", (a,))
    actions.mark_empty(conn, a)
    finish("k3", a, b)
    ok("really empty: nothing left, never below", state(a) == ("empty", 0), state(a))
done()
