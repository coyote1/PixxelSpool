"""Learning from weighings: how much a line really uses, whether a scale is off, and what an empty spool weighs."""
import json, time
from datetime import datetime, timedelta
from helper import begin, done, ok
from filament_tool import actions, brands, db, learning, scales, settings, stats, wireless_reader as wr

begin()
T0 = datetime.now() - timedelta(days=10)
at = lambda h: (T0 + timedelta(hours=h)).strftime("%Y-%m-%d %H:%M:%S")


def new_spool(c, pid, **k):
    c.execute("INSERT INTO spools (product_id,remain_pct) VALUES (?,100)", (pid,))
    i = c.execute("SELECT MAX(id) FROM spools").fetchone()[0]
    for a, v in k.items():
        c.execute(f"UPDATE spools SET {a}=? WHERE id=?", (v, i))
    return i


n = [0]


def printed(c, sid, h, g, mins=60, state="finish", note=None, **d):
    n[0] += 1
    c.execute("INSERT INTO prints (ts,task,name,state,grams,detail,minutes,note) VALUES (?,?,?,?,?,?,?,?)",
              (at(h), f"L{n[0]}", "x", state, g, json.dumps([{"spool_id": sid, "grams": g, **d}] if sid else []), mins, note))


def weighed(c, sid, h, g, src="s:0"):
    c.execute("INSERT INTO weighings (ts,spool_id,g,src) VALUES (?,?,?,?)", (at(h), sid, g, src))


stretches = lambda c, s: json.loads((c.execute("SELECT data FROM yields WHERE spool_id=?", (s,)).fetchone() or ["[]"])[0])
with db.session(write=True) as c:
    c.execute("DELETE FROM prints")
    line = c.execute("SELECT id FROM lines WHERE brand IS NULL LIMIT 1").fetchone()["id"]
    p = c.execute("SELECT id FROM products WHERE line_id=? LIMIT 1", (line,)).fetchone()["id"]
    a = new_spool(c, p)
    weighed(c, a, 0, 1250)
    printed(c, a, 2, 104)
    printed(c, a, 5, 104)
    weighed(c, a, 6, 1050)
    printed(c, a, 8, 52)
    weighed(c, a, 9, 1000)
    printed(c, a, 12, 156)
    weighed(c, a, 13, 850)
    learning.refresh(c)
    ok("two stretches, the short one goes into the next", stretches(c, a) == [[1.04, 200], [1.04, 200]], stretches(c, a))
    ok("not enough yet", stats.yield_of(c, line) == 1.0)
    printed(c, a, 20, 208)
    weighed(c, a, 21, 650)
    learning.refresh(c)
    ok("factor", stats.yield_of(c, line) == 1.04, stats.known_yields(c, line))
    ok("overview", learning.overview(c)[0]["factor"] == 1.04 and learning.overview(c)[0]["grams"] == 600, learning.overview(c))
    b = new_spool(c, p)
    weighed(c, b, 0, 1250)
    printed(c, b, 3, 150)
    weighed(c, b, 4, 1050)
    learning.refresh(c)
    ok("a print is missing: not used", stretches(c, b) == [])
    b = new_spool(c, p)
    weighed(c, b, 30, 1250)
    printed(c, None, 32, 0, note="file")
    printed(c, b, 33, 200)
    weighed(c, b, 34, 1050)
    learning.refresh(c)
    ok("a print without amounts", stretches(c, b) == [])
    b = new_spool(c, p)
    weighed(c, b, 40, 1250)
    printed(c, b, 40.5, 200)
    weighed(c, b, 42, 1050)
    learning.refresh(c)
    ok("ran while it was weighed", stretches(c, b) == [])
    b = new_spool(c, p)
    weighed(c, b, 50, 1250)
    printed(c, b, 55, 200, due=.5)
    weighed(c, b, 56, 1050)
    learning.refresh(c)
    ok("paused, longer than announced", stretches(c, b) == [])
    b = new_spool(c, p)
    weighed(c, b, 60, 1250)
    weighed(c, b, 62.5, 1150)
    printed(c, b, 63, 206, due=.5)
    weighed(c, b, 64, 1050)
    learning.refresh(c)
    ok("weighed in between counts as a whole", stretches(c, b) == [[1.03, 200]], stretches(c, b))
    b = new_spool(c, p)
    weighed(c, b, 70, 1250)
    printed(c, b, 73, 200, state="failed")
    weighed(c, b, 74, 1050)
    learning.refresh(c)
    ok("a failed print", stretches(c, b) == [])
    b = new_spool(c, p)
    weighed(c, b, 80, 1250, "s:0")
    printed(c, b, 83, 200)
    weighed(c, b, 84, 1050, "s:5")
    learning.refresh(c)
    ok("scale calibrated in between", stretches(c, b) == [])
    b = new_spool(c, p)
    weighed(c, b, 90, 1250)
    weighed(c, b, 91, 1450)
    printed(c, b, 93, 210)
    weighed(c, b, 94, 1250)
    learning.refresh(c)
    ok("heavier: starts over", stretches(c, b) == [[1.05, 200]], stretches(c, b))
    c.execute("INSERT INTO seats (printer,task,data) VALUES ('zz','t',?)", (json.dumps({"A": [{"spool_id": b}]}),))
    weighed(c, b, 95, 1000)
    learning.refresh(c)
    ok("print runs: as before", stretches(c, b) == [[1.05, 200]])
    c.execute("DELETE FROM seats")
    r = brands.weigh(c, b, 700)
    ok("by hand is noted", c.execute("SELECT g,src FROM weighings ORDER BY id DESC LIMIT 1").fetchone()[:] == (700.0, "hand"))
    brands.weigh(c, b, None, net=300)
    ok("filament only is not", c.execute("SELECT COUNT(*) FROM weighings WHERE src='hand'").fetchone()[0] == 1)
    actions.delete_spool(c, b)
    ok("deleted with the spool", not c.execute("SELECT 1 FROM weighings WHERE spool_id=?", (b,)).fetchone()
       and stretches(c, b) == [])
    x = new_spool(c, p, remain_pct=80, weighed=1)
    stats.record_print(c, "rec1", "r", "finish", [{"spool_id": x, "grams": 104, "slot": None}])
    q = c.execute("SELECT remain_pct,weight_g FROM spools WHERE id=?", (x,)).fetchone()
    ok("counted off with it", abs(q["remain_pct"] - 70) < .2, q["remain_pct"])
with db.session(write=True) as c:
    z = new_spool(c, p)
    for g in range(1250, 249, -1):
        learning.note(c, z, g, "s:9")
    q = [r[0] for r in c.execute("SELECT g FROM weighings WHERE spool_id=? ORDER BY id", (z,))]
    ok("gram by gram: the whole spool stays known", q[0] == 1250 and q[-1] == 250 and len(q) < 70, (len(q), q[:4]))
settings.save({**settings.load(), "weigh_learn": False})
with db.session() as c:
    ok("switched off", stats.yield_of(c, line) == 1.0)
settings.save({**settings.load(), "weigh_learn": True})
spools = lambda *v: [{"spool": i, "line": l, "off": o} for i, (l, o) in enumerate(v)]
verdict = learning.verdict
ok("few", verdict(spools((0, -8), (0, -8)))["state"] == "few")
ok("fits", verdict(spools((0, -1), (0, 0), (0, 2)))["state"] == "ok")
ok("off", verdict(spools((0, -8), (0, -7), (0, -9), (0, 1))) == {"n": 4, "need": 3, "state": "off", "off": -8},
   verdict(spools((0, -8), (0, -7), (0, -9), (0, 1))))
ok("one line only", verdict(spools((7, -14), (7, -12), (7, -13)))["state"] == "line"
   and verdict(spools((7, -14), (7, -12), (7, -13), (0, 0), (0, 0), (0, 0)))["state"] == "line")
ok("two lines the same way", verdict(spools((7, -14), (7, -12), (9, -13)))["state"] == "off")
ok("against each other", verdict(spools((7, -14), (7, -12), (9, 13)))["state"] == "few")
ok("spread", verdict(spools((0, -20), (0, 1), (0, 2)))["state"] == "ok")

# through a scale
for r in list(wr.entries()):
    wr.remove(r["id"])
me = wr.pair(wr.new_code()["code"], "Scale", "0.9.4-esphome", "neo")
entry = lambda: wr.entry(me["id"])
wr.keep(entry(), kind="scale")
empty = []
with db.session(write=True) as c:
    for i in range(5):
        empty.append(new_spool(c, p, remain_pct=5))
tare = 250
for i, s in enumerate(empty[:3]):
    scales.weigh(entry(), s, tare - 8 + (i - 1), show=True)
    with db.session(write=True) as c:
        actions.mark_empty(c, s)
ok("three empty ones", [x["off"] for x in entry()["empties"]] == [-9, -8, -7], entry().get("empties"))
ch = scales.about(entry())["check"]
ok("scale says so", ch["state"] == "off" and ch["off"] == -8, ch)
scales.weigh(entry(), empty[0], tare - 8)
ok("the same one counts once", len(entry()["empties"]) == 3)
scales.weigh(entry(), empty[3], tare + 8)
with db.session(write=True) as c:
    actions.mark_empty(c, empty[3])
ok("a rest on it is no fault", entry()["empties"][-1]["off"] == 0)
with db.session(write=True) as c:
    actions.mark_empty(c, empty[4])
ok("not weighed: nothing", len(entry()["empties"]) == 4)
scales.check(me["id"], "later")
ok("later", scales.about(entry())["check"]["state"] == "few")
st = scales._state(me["id"])
wr.keep(entry(), empties=[{"spool": 1, "line": 0, "off": -8, "at": 1}])
st["order"] = {"id": 5, "do": "calibrate", "g": 1000, "at": time.time(), "state": "waiting", "loaded": True}
scales._order_result(entry(), st, {"ack": 5, "ack_ok": True})
ok("calibrated: starts over", not entry().get("empties") and entry().get("cal_at"))
with db.session(write=True) as c:
    c.execute("INSERT INTO lines (name,brand,spool_g) VALUES ('PLA X','Foo',200)")
    fl = c.execute("SELECT MAX(id) FROM lines").fetchone()[0]
wr.keep(entry(), empties=[{"spool": i, "line": fl, "off": -14, "at": 1} for i in range(3)])
ch = scales.about(entry())["check"]
ok("its empty spool", ch["state"] == "line" and ch["name"] == "Foo PLA X" and ch["tare"] == 200, ch)
scales.check(me["id"], "tare")
with db.session() as c:
    ok("taken over", c.execute("SELECT spool_g FROM lines WHERE id=?", (fl,)).fetchone()[0] == 186 and not entry().get("empties"))

# undo
with db.session(write=True) as c:
    u = new_spool(c, p, remain_pct=90)
scales._last.clear()
scales.weigh(entry(), u, 1003.4, show=True)
with db.session() as c:
    ok("to the gram, with the scale", c.execute("SELECT g,src FROM weighings WHERE spool_id=?", (u,)).fetchone()[:] == (1003.4,
            f"{me['id']}:{entry()['cal_at']}"))
scales.undo(me["id"], u)
with db.session() as c:
    ok("undone", not c.execute("SELECT 1 FROM weighings WHERE spool_id=?", (u,)).fetchone())

done()
