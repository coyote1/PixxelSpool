"""Prints booked on spools: from start to end, with a refill, a restart, a wrong guess, corrections."""
import sqlite3, time
from helper import begin, clear, done, new_spool, notes, ok, printer, prints, put_in, report, spool, step, tray, unit, used, watcher
from filament_tool import actions, db, stats

begin()
EMPTY = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
SLOT = "AMS 1 · Slot 1"
CHIP = "AB" * 16
WEIGHTS = {SLOT: 200}
JOB = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)


def begin_with():
    # A spool lies in slot 1 of the AMS, the printer has nothing to do.
    clear()
    p, w = printer(weights=WEIGHTS), watcher()
    s = new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=unit(tray(0), *EMPTY, bits="1"))
    put_in(SLOT, s)
    return p, w, s


def run(p, w, *percent, end=None, job=JOB):
    step(p, w, gcode_state="PREPARE", mc_percent=0, **job)
    for x in percent:
        step(p, w, gcode_state="RUNNING", mc_percent=x)
    if end:
        step(p, w, gcode_state=end, mc_percent=100)


def taken_out(p, w):
    step(p, w, ams=unit({"id": "0"}, *EMPTY, bits="0"), gcode_state="PAUSE", mc_percent=20)


def put_back(p, w, chip=None, **k):
    step(p, w, ams=unit(tray(0, chip, **k), *EMPTY, bits="1"))


# from start to end
p, w, s = begin_with()
run(p, w, 50, end="FINISH")
x = prints()
ok("booked", [(y["state"], y["grams"]) for y in x] == [("finish", 200)] and used(x[0]) == [(s, 200)]
   and spool(s)["remain_pct"] == 80 and spool(s)["status"] == "in_use", (x, spool(s)))
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("reported again: still one", len(prints()) == 1 and spool(s)["remain_pct"] == 80)
run(p, w, 50, end="FINISH")
ok("the same id again on this day: the same print", len(prints()) == 1 and spool(s)["remain_pct"] == 80)

# another spool during the print, guessed wrongly; its chip is read after the end
p, w, a = begin_with()
guess = new_spool()
real = new_spool(tray_uid=CHIP, remain_pct=100)
run(p, w, 10)
taken_out(p, w)
put_back(p, w)
put_in(SLOT, guess)
step(p, w, gcode_state="RUNNING", mc_percent=30)
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("each its part", used(prints()[0]) == [(a, 60), (guess, 140)] and spool(guess)["remain_pct"] == 86, prints())
put_back(p, w, CHIP, remain=84)
ok("chip read after the end: moved to the right one", used(prints()[0]) == [(a, 60), (real, 140)]
   and spool(real)["remain_pct"] == 84 and spool(a)["remain_pct"] == 94, prints())
ok("the wrong one is as before", [spool(guess)[k] for k in ("status", "ams_slot", "remain_pct", "opened_at")] == ["stored", None,
        None, None], spool(guess))

# the same, but the chip is read while it still prints
p, w, a = begin_with()
guess = new_spool()
real = new_spool(tray_uid=CHIP, remain_pct=100)
run(p, w, 10)
taken_out(p, w)
put_back(p, w)
put_in(SLOT, guess)
step(p, w, gcode_state="RUNNING", mc_percent=30)
put_back(p, w, CHIP, remain=95)
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("chip read during the print", used(prints()[0]) == [(a, 60), (real, 140)] and spool(guess)["remain_pct"] is None
   and spool(guess)["opened_at"] is None, (prints(), spool(guess)))

# cancelled
p, w, s = begin_with()
run(p, w, 60)
step(p, w, gcode_state="FAILED", mc_percent=0)
x = prints()
ok("cancelled, the printer reports 0 %: what it had printed", x[0]["state"] == "failed" and x[0]["grams"] == 120
   and spool(s)["remain_pct"] == 88, x)
ok("... and asks to weigh", notes()[-1][0].startswith("Print not finished: {0}. Weigh"), notes())
p, w, s = begin_with()
run(p, w, 60)
step(p, w, gcode_state="IDLE", mc_percent=60)
ok("cancelled, the printer only says idle: nothing booked", not prints() and spool(s)["remain_pct"] == 100 and not notes(),
   prints())

# the app restarts
p, w, s = begin_with()
run(p, w, 95)
p, w = printer(), watcher()
step(p, w, gcode_state="FINISH", mc_percent=100, ams=unit(tray(0), *EMPTY, bits="1"), **JOB)
step(p, w, mc_percent=100)
x = prints()
ok("ended meanwhile, file not readable: there, without amounts", len(x) == 1 and x[0]["grams"] == 0 and x[0]["note"] == "file"
   and spool(s)["remain_pct"] == 100, x)
ok("... and says so", any(n[0] == "Print finished: {0}" for n in notes()) and any("could not be read" in n[0] for n in notes()),
   notes())
with db.session() as c:
    ok("nothing is left behind", not c.execute("SELECT 1 FROM seats").fetchone())
p, w, s = begin_with()
run(p, w, 50)
p, w = printer(weights=WEIGHTS), watcher()
step(p, w, gcode_state="RUNNING", mc_percent=60, ams=unit(tray(0), *EMPTY, bits="1"), **JOB)
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("restart in the middle", used(prints()[0]) == [(s, 200)] and spool(s)["remain_pct"] == 80, prints())

# a print without an id of its own (LAN): spool changed, restart, end; then the same file twice in a row
LOCAL = {**JOB, "subtask_id": "0", "task_id": "0"}
p, w, a = begin_with()
b = new_spool(remain_pct=100)
run(p, w, 40, job=LOCAL)
step(p, w, ams=unit({"id": "0"}, *EMPTY, bits="0"))
put_back(p, w)
put_in(SLOT, b)
step(p, w, mc_percent=50)
p, w = printer(weights=WEIGHTS), watcher()
step(p, w, gcode_state="RUNNING", mc_percent=60, ams=unit(tray(0), *EMPTY, bits="1"), **LOCAL)
step(p, w, gcode_state="FINISH", mc_percent=100)
step(p, w, mc_percent=100)
ok("LAN print: spool changed, then a restart", [used(x) for x in prints()] == [[(a, 100), (b, 100)]]
   and spool(a)["remain_pct"] == 90 == spool(b)["remain_pct"], prints())
time.sleep(1.1)
step(p, w, gcode_state="PREPARE", mc_percent=0)
step(p, w, gcode_state="RUNNING", mc_percent=50)
report(p, gcode_state="FINISH", mc_percent=100)
time.sleep(1.1)
step(p, w, gcode_state="PREPARE", mc_percent=0)
step(p, w, gcode_state="RUNNING", mc_percent=30)
step(p, w, gcode_state="FAILED", mc_percent=30)
x = [(y["state"], y["grams"]) for y in prints()]
ok("the same LAN file again and again: every one counts, also when its end was only seen with the next start",
   x == [("finish", 200), ("finish", 200), ("failed", 60)] and spool(b)["remain_pct"] == 64, (x, spool(b)))


# amounts corrected by hand
def booked(grams, **k):
    clear()
    s = new_spool(ams_bound=1, **k)
    with db.session(write=True) as c:
        stats.record_print(c, "k", "n", "finish", [{"spool_id": s, "grams": grams, "slot": SLOT, "bound": True}])
        return s, c.execute("SELECT MAX(id) FROM prints").fetchone()[0]


s, n = booked(100, remain_pct=3)
left = [spool(s)["remain_pct"]]
for g in (20, 500, 0, 10):
    with db.session(write=True) as c:
        stats.set_usage(c, n, [{"spool_id": s, "grams": g, "slot": SLOT}])
    left.append(spool(s)["remain_pct"])
ok("corrected, never below 0 and always from the same start", left == [0, 1, 0, 3, 2], left)
s, n = booked(200, remain_pct=5)
with db.session(write=True) as c:
    actions.mark_empty(c, s)
    stats.set_usage(c, n, [{"spool_id": s, "grams": 60, "slot": SLOT}])
ok("used up stays used up", spool(s)["status"] == "empty" and spool(s)["remain_pct"] == 0, spool(s))

# trouble on the way
p, w, s = begin_with()
q = printer("t2", alone=False)
seen = []


def look(pid, b):
    if pid == "t1":
        raise ValueError("x")
    seen.append(pid)
    return False


w._printer = look
try:
    w.check()
except ValueError:
    pass
ok("an error with one printer does not keep the others from being looked at", seen == ["t2"], seen)
p, w, s = begin_with()
run(p, w, 50)
other = sqlite3.connect(str(db.DB_PATH), isolation_level=None)
connect = db.connect


def quick(path=None):
    c = sqlite3.connect(str(path or db.DB_PATH), timeout=.2)
    c.row_factory = sqlite3.Row
    return c


db.connect = quick
other.execute("BEGIN IMMEDIATE")
report(p, gcode_state="FINISH", mc_percent=100)
try:
    w.check()
    ok("the database was locked", False)
except sqlite3.OperationalError:
    pass
other.execute("COMMIT")
db.connect = connect
w.check()
w.check()
ok("database locked at the end of a print: booked at the next look, once",
   [used(x) for x in prints()] == [[(s, 200)]] and spool(s)["remain_pct"] == 80
   and [n[0] for n in notes()] == ["Print finished: {0}"], (prints(), notes()))

done()
