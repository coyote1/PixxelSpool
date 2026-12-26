"""Amounts weighed by hand come off as entered and teach nothing; those of a print file come off with the learned factor."""
import json
from datetime import datetime, timedelta
from helper import begin, clear, done, ok
from filament_tool import db, learning, stats

begin()
T0 = datetime.now() - timedelta(days=20)
T = lambda h: (T0 + timedelta(hours=h)).strftime("%Y-%m-%d %H:%M:%S")
clear()
with db.session(write=True) as c:
    c.execute("DELETE FROM weighings")
    c.execute("DELETE FROM yields")
    L = c.execute("SELECT id FROM lines WHERE name LIKE 'PLA%' LIMIT 1").fetchone()[0]
    pr = c.execute("SELECT id FROM products WHERE line_id=? LIMIT 1", (L,)).fetchone()[0]
    def new():
        return c.execute("INSERT INTO spools (product_id,remain_pct,weight_g,weighed) VALUES (?,100,1000,1)", (pr,)).lastrowid
    def printed(s, h, g, n, state="finish", note=None):
        c.execute("INSERT INTO prints (ts,task,name,state,grams,detail,minutes,note) VALUES (?,?,'x',?,?,?,60,?)",
                  (T(h), n, state, g, json.dumps([{"spool_id": s, "grams": g}]), note))
    def weighed(s, h, g):
        c.execute("INSERT INTO weighings (ts,spool_id,g,src) VALUES (?,?,?,'s:0')", (T(h), s, g))
    rest = lambda s: c.execute("SELECT remain_pct FROM spools WHERE id=?", (s,)).fetchone()[0]
    pid = lambda t: c.execute("SELECT id FROM prints WHERE task=?", (t,)).fetchone()[0]
    # a weighed print in every stretch: 30 real grams more came off, the factor stays that of the files
    a = new()
    for i in range(4):
        weighed(a, i * 10, 1250 - i * 230)
        if i < 3:
            printed(a, i * 10 + 3, 216, f"p{i}")
            printed(a, i * 10 + 6, 30, f"q{i}", "failed", "hand")
    learning.refresh(c)
    ok("learned from the print files only", abs(stats.yield_of(c, L) - 1.08) < 1e-6,
       (stats.yield_of(c, L), learning.stretches(c, L)))
    a = new()  # the rest needs a factor whatever the first check says
    for i in range(6):
        weighed(a, i * 10, 1250 - i * 200)
        if i < 5:
            printed(a, i * 10 + 3, 216, f"r{i}")
    learning.refresh(c)
    assert abs(stats.yield_of(c, L) - 1.08) < 1e-6, learning.stretches(c, L)
    b = new()
    stats.record_print(c, "f1", "f", "failed", [{"spool_id": b, "grams": 200, "slot": None}], 50)
    ok("estimate of the file: with the factor", round(rest(b), 1) == 90.7, rest(b))
    stats.set_usage(c, pid("f1"), [{"spool_id": b, "grams": 150}])
    ok("150 g weighed: 150 g", rest(b) == 85, rest(b))
    stats.set_usage(c, pid("f1"), [{"spool_id": b, "grams": 100}])
    ok("corrected to 100 g: 100 g", rest(b) == 90, rest(b))
    s = new()
    stats.record_print(c, "s1", "s", "finish", [{"spool_id": s, "grams": 200, "slot": None}])
    c.execute("UPDATE prints SET skipped=1 WHERE task='s1'")
    stats.set_usage(c, pid("s1"), [{"spool_id": s, "grams": 150}])
    ok("objects skipped, weighed: as entered", rest(s) == 85, rest(s))
    f = new()
    stats.record_print(c, "g1", "g", "finish", [], note="file")
    stats.set_usage(c, pid("g1"), [{"spool_id": f, "grams": 216}])
    ok("finished, grams of the slicer: with the factor", rest(f) == 80, rest(f))
    # a spool that ran out, half of it weighed prints: says nothing; 5 % do no harm
    for n, share, want in (("half", .5, False), ("a little", .05, True)):
        e = new()
        c.execute("UPDATE spools SET status='empty', opened_at=?, ran_out=? WHERE id=?", (T(100), T(200), e))
        printed(e, 110, 1050 * (1 - share), "e" + n)
        printed(e, 120, 1050 * share, "h" + n, "failed", "hand")
        stats.learn(c)
        g = c.execute("SELECT ran_g FROM spools WHERE id=?", (e,)).fetchone()[0]
        ok(f"ran out, {n} of it weighed prints", (g is not None) == want, g)

done()
