"""A spool marked as empty because a print was booked with far too much: the amount is corrected, then the spool comes back."""
import json

from helper import done, ok

from filament_tool import actions, db, stats

db.init()
with db.session(write=True) as conn:
    pid = conn.execute("SELECT id FROM products ORDER BY id LIMIT 1").fetchone()["id"]
    state = lambda i: tuple(conn.execute("SELECT status, remain_pct FROM spools WHERE id = ?", (i,)).fetchone())
    book = lambda grams: stats.set_usage(conn, n, [{"spool_id": s, "grams": grams}])

    s = actions.add_manual(conn, pid)["id"]
    conn.execute("UPDATE spools SET ams_bound = 1, remain_pct = 90, weight_g = 1000 WHERE id = ?", (s,))
    stats.record_print(conn, "k1", "Vase", "finish", [{"spool_id": s, "grams": 1000, "bound": True}])
    n = conn.execute("SELECT MAX(id) FROM prints").fetchone()[0]
    ok("booked down to nothing", state(s)[1] == 0, state(s))
    actions.mark_empty(conn, s)
    book(150)
    ok("corrected: it stays marked as empty", state(s)[0] == "empty", state(s))
    book(200)
    actions.put_back(conn, s)
    ok("back in the storage it has what the corrected print left", state(s) == ("stored", 70), state(s))
    book(100)
    ok("and a further correction starts from the same amount", state(s)[1] == 80, state(s))

    # a print that ends after the spool was marked as empty takes nothing off it, as before
    actions.mark_empty(conn, s)
    stats.record_print(conn, "k2", "Box", "finish", [{"spool_id": s, "grams": 50, "bound": True}])
    d = json.loads(conn.execute("SELECT detail FROM prints ORDER BY id DESC LIMIT 1").fetchone()[0])
    ok("a print after that changes nothing", state(s) == ("empty", 80) and not d[0].get("off"), (state(s), d))
done()
