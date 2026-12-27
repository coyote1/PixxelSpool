"""One print ends and the next begins while the printer cannot be reached; and what else only shows after days."""
import logging
import random
import time
from helper import Clock, begin, clear, done, new_spool, notes, ok, printer, prints, put_in, report, step, tray, unit, used, watcher
from filament_tool import amsmatch, bambu, db, hms, logic, printerfiles, watcher as watching

begin()

# ------------------------------------------------------------ the next print is not the one before
other = bambu._other_print
for name, old, new, want in (
        ("the same report", ("1", "a"), ("1", "a"), False), ("another print", ("1", "a"), ("2", "b"), True),
        ("the same file sent again", ("1", "a"), ("2", "a"), True), ("the id is not there yet", ("", ""), ("2", "b"), False),
        ("the id is gone for a moment", ("1", "a"), ("", ""), False), ("first the name, then the id", ("local::a", "a"), ("2", "a"), False),
        ("the job number comes later", ("local::a", "a"), ("local:7:a", "a"), False),
        ("another file at the printer", ("local:7:a", "a"), ("local:7:b", "b"), True),
        ("the same file again at the printer", ("local:7:a", "a"), ("local:8:a", "a"), True)):
    ok(f"another print? {name}", other(old, new) is want)

clear()
p = printer(weights={})
U = unit(*[tray(i, color=c) for i, c in enumerate(("FF0000FF", "00FF00FF", "0000FFFF", "FFFFFFFF"))])
p._map_at = time.time()
report(p, gcode_state="PREPARE", mc_percent=0, subtask_id="1", task_id="1", subtask_name="a", ams={**U, "tray_now": "2"}, ams_mapping=[2, 3])
p._map_at = time.time()
report(p, gcode_state="RUNNING", mc_percent=87, mc_remaining_time=10, ams={**U, "tray_now": "2"})
n = p.print_no
report(p, gcode_state="RUNNING", mc_percent=88, mc_remaining_time=9)
ok("the same print goes on: its slots stay", p.print_no == n and bambu.job(p.snapshot())["mapping"] == [2, 3])
p._map_at -= 3600       # an hour later: a full report of the next print, the A1 does not say its slots again
report(p, gcode_state="RUNNING", mc_percent=32, mc_remaining_time=34, subtask_id="2", task_id="2", subtask_name="b", ams={**U, "tray_now": "3"})
ok("the next print has nothing of the one before", (p.print_no, not bambu.job(p.snapshot())["mapping"], p._used, round(p.total_min))
   == (n + 1, True, {"AMS 1 · Slot 4"}, 50), (p.print_no, bambu.job(p.snapshot())["mapping"], p._used, p.total_min))

# ------------------------------------------------------------ the first reports after the gap say little, or the next print is over already
A1, B1, NONE = dict(subtask_id="1", task_id="1", subtask_name="a"), dict(subtask_id="2", task_id="2", subtask_name="b"), dict(subtask_id="0", task_id="0", subtask_name="")


def gap():
    """A print from slot 4 is on its way, then the printer is out of reach for an hour."""
    clear()
    p, w = printer(weights={"AMS 1 · Slot 4": 100}), watcher()
    step(p, w, gcode_state="IDLE", ams=U)
    put_in("AMS 1 · Slot 1", new_spool(remain_pct=100)), put_in("AMS 1 · Slot 4", new_spool(remain_pct=100))
    p._map_at = time.time()
    step(p, w, gcode_state="PREPARE", mc_percent=0, ams={**U, "tray_now": "3"}, ams_mapping=[3], **A1)
    p._map_at = time.time()
    step(p, w, gcode_state="RUNNING", mc_percent=62, mc_remaining_time=30)
    p._map_at -= 3600
    w._last[p.pid]["at"] -= 3600
    return p, w


for state in ("FAILED", "FINISH"):
    p, w = gap()
    step(p, w, gcode_state=state, mc_percent=31, mc_remaining_time=40, ams={**U, "tray_now": "255"}, **B1)
    ok(f"the next print is over already ({state}): nothing of the one before", (bambu.job(p.snapshot())["mapping"], p._used, p.total_min) in (([], set(), None), (None, set(), None)),
       (bambu.job(p.snapshot())["mapping"], p._used, p.total_min))
p, w = gap()
step(p, w, gcode_state="PREPARE", mc_percent=0, ams={**U, "tray_now": "255"}, **NONE)
step(p, w, gcode_state="PREPARE", mc_percent=0, subtask_name="b")
step(p, w, gcode_state="RUNNING", mc_percent=1, mc_remaining_time=40, **B1)
ok("the next print has no name at first: no empty entry for the one before", not prints() and not bambu.job(p.snapshot())["mapping"], prints())
p, w = gap()
step(p, w, gcode_state="RUNNING", mc_percent=30, mc_remaining_time=35, ams={**U, "tray_now": "0"}, **NONE)
step(p, w, gcode_state="RUNNING", mc_percent=31, mc_remaining_time=34, **B1)
ok("... also while it prints already", not bambu.job(p.snapshot())["mapping"] and p._used == {"AMS 1 · Slot 1"} and round(p.total_min) in (49, 50), (bambu.job(p.snapshot())["mapping"], p._used, p.total_min))

# ------------------------------------------------------------ the slots of a print are not known: only what is certain
slot = lambda n, color, ams=1: {"name": n, "type": "PLA", "color": color, "ams": ams}
LOADED = [slot("1", "AE835B"), slot("3", "5E43B7"), slot("Ext", "FF6A13", 0)]
TWO, ONE = [("PLA", "5E43B7", 48.0), ("PLA", "FF6A13", 29.6)], [("PLA", "FF6A13", 29.6)]
guess = printerfiles.guess_slots
ok("one nozzle, two colors: not from the external spool", guess(TWO, LOADED, set()) == {} and guess(TWO, LOADED, {"3"}) == {}, guess(TWO, LOADED, set()))
ok("... one color can come from it", guess(ONE, LOADED, set()) == {"Ext": 29.6})
ok("... both from the AMS", guess([TWO[0], ("PLA", "AE835B", 5)], LOADED, set()) == {"3": 48.0, "1": 5})
ok("two nozzles: one of them can print from its external spool", guess(TWO, [*LOADED, slot("Ext 2", "000000", 0)], set()) == {"3": 48.0, "Ext": 29.6})

# ------------------------------------------------------------ nobody saw how a print ended: not booked, but told, once
UNSEEN = "PixxelSpool did not see how {0} ended, so it is not booked. Please check what is left on your spools."
A, B = dict(subtask_id="1", task_id="1", subtask_name="Vase", gcode_file="a.3mf", mapping=[0], plate_idx=1), dict(subtask_id="2", task_id="2", subtask_name="Box")
LAN = dict(subtask_id="0", task_id="0")
unseen = lambda: [n[1] for n in notes() if n[0] == UNSEEN]


def links():
    with db.session() as c:
        return [r[0] for r in c.execute("SELECT link FROM notices WHERE title = ?", (UNSEEN,))]


def half(job=A, far=50, slots=1):
    """A print is half done."""
    clear()
    p, w = printer(weights={f"AMS 1 · Slot {i + 1}": 200 for i in range(slots)}), watcher()
    ids = [new_spool(remain_pct=100) for _ in range(slots)]
    ams = unit(*[tray(i) if i < slots else {"id": str(i)} for i in range(4)], bits="1" if slots == 1 else "3")
    step(p, w, gcode_state="IDLE", ams=ams)
    for i, x in enumerate(ids):
        put_in(f"AMS 1 · Slot {i + 1}", x)
    step(p, w, gcode_state="PREPARE", mc_percent=0, **{**job, "mapping": list(range(slots))})
    step(p, w, gcode_state="RUNNING", mc_percent=far)
    return p, w, ids, ams


watching.time = clock = Clock(running=True)
for what, after, want in (("the next one runs", dict(gcode_state="RUNNING", mc_percent=20, **B), True), ("the next one is further", dict(gcode_state="RUNNING", mc_percent=80, **B), True),
                          ("the next one is over, too", dict(gcode_state="FINISH", mc_percent=100, **B), True), ("the printer does nothing", dict(gcode_state="IDLE", mc_percent=0), True),
                          ("it still runs", dict(gcode_state="RUNNING", mc_percent=80), False), ("it is finished", dict(gcode_state="FINISH", mc_percent=100), False)):
    p, w, (s,), _ = half()
    clock.go(3600)
    step(p, w, **after)
    step(p, w)
    ok(f"out of reach for an hour, then {what}", unseen() == ([["Vase"]] if want else []) and links() == ([f"spool:{s}"] if want else [])
       and not [x for x in prints() if want and x["name"] == "Vase"], (notes(), links(), prints()))
p, w, _, _ = half(slots=2)
clock.go(3600)
step(p, w, gcode_state="RUNNING", mc_percent=20, **B)
ok("several spools: the storage", links() == ["view:storage"], links())
p, w, _, _ = half(far=0)
clock.go(3600)
step(p, w, gcode_state="IDLE")
ok("nothing was printed yet: nothing to tell", not unseen(), notes())
p, w, _, _ = half()
step(p, w, gcode_state="IDLE")
ok("cancelled while PixxelSpool looked: no notice", not unseen(), notes())
p, w, _, _ = half({**A, **LAN})
clock.go(3600)
step(p, w, gcode_state="RUNNING", mc_percent=60, **{**A, "subtask_id": "9", "task_id": "9"})
ok("its id came during the gap: the same print", not unseen(), notes())

for what, after, want in (("the next one runs", dict(gcode_state="RUNNING", mc_percent=20, **B), True), ("the next one is over, too", dict(gcode_state="FINISH", mc_percent=100, **B), True),
                          ("the printer does nothing", dict(gcode_state="IDLE", mc_percent=0), True), ("it still runs", dict(gcode_state="RUNNING", mc_percent=80, **A), False),
                          ("it is finished", dict(gcode_state="FINISH", mc_percent=100, **A), False)):
    ams = half()[3]
    for _ in range(2):      # told once, also when PixxelSpool restarts again
        p, w = printer(weights={"AMS 1 · Slot 1": 200}), watcher()
        step(p, w, ams=ams, **after)
        step(p, w)
    ok(f"PixxelSpool was off, then {what}", unseen() == ([["Vase"]] if want else []), notes())
watching.time = time

# ------------------------------------------------------------ a new spool put in during a print, added only after it
E = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
S, CHIP = "AMS 1 · Slot 1", "AB" * 16
JOB = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
for what, ranout, old, want in (("ran out", True, False, "new"), ("changed by hand, the old one came back as far as is known", False, False, "one"),
                                ("ran out, but that print is long ago", True, True, "none")):
    clear()
    p, w = printer(weights={S: 200}), watcher()
    a = new_spool(remain_pct=100, tray_uid="CD" * 16, price=20)
    step(p, w, gcode_state="IDLE", ams=unit(tray(0), *E, bits="1"))
    put_in(S, a)
    step(p, w, gcode_state="PREPARE", mc_percent=0, **JOB)
    step(p, w, gcode_state="RUNNING", mc_percent=30)
    step(p, w, gcode_state="PAUSE", mc_percent=30, hms=[{"attr": 0x07002000, "code": 0x00020001}] if ranout else [])
    step(p, w, ams=unit({"id": "0"}, *E, bits="0"))
    with db.session(write=True) as c:
        c.execute("UPDATE spools SET ams_slot = NULL, printer_id = NULL WHERE id = ?", (a,))
    step(p, w, ams=unit(tray(0), *E, bits="1"))
    step(p, w, gcode_state="RUNNING", mc_percent=60, hms=[])
    step(p, w, gcode_state="FINISH", mc_percent=100)
    before = used(prints()[0])
    if old:
        with db.session(write=True) as c:
            c.execute("UPDATE prints SET ts = datetime(ts, '-3 days')")
    step(p, w, ams=unit(tray(0, CHIP, remain=86, tray_info_idx="GFA00", tray_sub_brands="PLA Basic", tray_weight="1000"), *E, bits="1"))
    t = next(x for x in p.state["trays"] if x["tray_uuid"] == CHIP)
    with db.session(write=True) as c:
        b = amsmatch.adopt_ams(c, {**t, "printer": p.pid}, c.execute("SELECT product_id FROM spools WHERE id = ?", (a,)).fetchone()[0])["id"]
    now = used(prints()[0])
    ok(f"new spool during a print ({what})", now == ([(a, 60.0), (b, 140.0)] if want == "new" else before) and (want != "none" or now[1][0] is None), (before, now))

# ------------------------------------------------------------ a new Bambu spool was in from the start, and is added only days later
FULL = dict(tray_info_idx="GFA00", tray_sub_brands="PLA Basic", tray_weight="1000")
for what, other, want in (("the same spool", CHIP, True), ("another one", "EF" * 16, False)):
    clear()
    p, w = printer(weights={S: 200}), watcher()
    step(p, w, gcode_state="IDLE", ams=unit(tray(0, CHIP, **FULL), *E, bits="1"))
    for n in ("77", "78"):
        step(p, w, gcode_state="PREPARE", mc_percent=0, **{**JOB, "subtask_id": n})
        step(p, w, gcode_state="RUNNING", mc_percent=50)
        step(p, w, gcode_state="FINISH", mc_percent=100)
    with db.session(write=True) as c:
        c.execute("UPDATE prints SET ts = datetime(ts, '-3 days')")
    before = [used(x) for x in prints()]
    step(p, w, ams=unit(tray(0, other, remain=60, **FULL), *E, bits="1"))
    t = next(x for x in p.state["trays"] if x["tray_uuid"] == other)
    with db.session(write=True) as c:
        b = amsmatch.adopt_ams(c, {**t, "printer": p.pid}, c.execute("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = 'PLA Basic' LIMIT 1").fetchone()[0])["id"]
    now = [used(x) for x in prints()]
    ok(f"added days after its prints: {what}", before == [[(None, 200)]] * 2 and now == [[(b if want else None, 200)]] * 2, (before, now))
clear()
p, w = printer(weights={S: 200}), watcher()
step(p, w, gcode_state="IDLE", ams=unit(tray(0, CHIP, **FULL), *E, bits="1"))
step(p, w, gcode_state="PREPARE", mc_percent=0, **JOB)
step(p, w, gcode_state="RUNNING", mc_percent=50, ams=unit(tray(0, "EF" * 16, **FULL), *E, bits="1"))
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("two unknown spools one after the other: whose share it is, nobody knows", "tag" not in prints()[0]["detail"][0], prints()[0]["detail"])

# ------------------------------------------------------------ last used: the same answer as looking at every entry
clear()
rnd = random.Random(7)
ids = [new_spool(remain_pct=100) for _ in range(12)]
with db.session(write=True) as c:
    c.execute("DELETE FROM usage")
    for i in range(900):
        c.execute("INSERT INTO usage (spool_id, ts, remain_pct) VALUES (?, datetime('2026-01-01', ?), ?)",
                  (rnd.choice(ids[:-1]), f"+{i} hours", rnd.randint(0, 100)))
    want = {r[0]: r[1] for r in c.execute("SELECT spool_id, MAX(ts) FROM (SELECT spool_id, ts, remain_pct, LAG(remain_pct) OVER (PARTITION BY spool_id ORDER BY id) AS prev "
                                          "FROM usage) WHERE prev IS NOT NULL AND remain_pct < prev GROUP BY spool_id")}
    ok("last used", logic.last_used(c) == want and len(want) == 11, (logic.last_used(c), want))
    ok("last used of one spool", logic.last_used(c, ids[0]) == {ids[0]: want[ids[0]]} and logic.last_used(c, ids[-1]) == {})

# ------------------------------------------------------------ the log
said = []


class Log(logging.Handler):
    def emit(self, r):
        said.append(r.getMessage())


h = Log()
logging.getLogger("filament_tool.hms").addHandler(h)
hms._mem.clear()
for _ in range(20):
    hms._texts("094", "de")
    for _ in range(100):
        if not hms._loading:
            break
        time.sleep(.01)
ok("no internet: tried once, not at every question", len([x for x in said if "not loaded" in x]) == 1, said)

said.clear()
logging.getLogger("bambu").addHandler(h)
q = printer(weights={})
tries = iter([bambu.Offline("Printer not reachable")] * 4 + [bambu.Offline("Something else")])


def fails(_cfg):
    try:
        raise next(tries)
    except StopIteration:
        q._stop = True


q._session, q._stop = fails, False
q._reload = type("R", (), {"clear": lambda s: None, "wait": lambda s, t=None: False, "set": lambda s: None})()
get, bambu.get = bambu.get, lambda pid: {"id": pid, "on": True, "serial": "0"}
q.run()
bambu.get = get
ok("a printer that is off is in the log once", said == ["Bambu: Printer not reachable", "Bambu: Something else"], said)
done()
