"""Prints that end while the app is off: booked at the next start, once, and only when it is surely the same one."""
import json, time
from datetime import datetime, timedelta
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, spool, step, tray, unit, used, watcher
from filament_tool import amsmatch, db, watcher as watching

begin()
EMPTY = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
SLOT = "AMS 1 · Slot 1"
CHIP = "CD" * 16
WEIGHTS = {SLOT: 200}
LEFT = 40           # minutes to go at the last look
JOB = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)


def start(**k):
    # A print runs, 60 % done.
    clear()
    p, w = printer(weights=WEIGHTS), watcher()
    s = new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=unit(tray(0), *EMPTY, bits="1"))
    put_in(SLOT, s)
    step(p, w, gcode_state="PREPARE", mc_percent=0, **{**JOB, **k})
    step(p, w, gcode_state="RUNNING", mc_percent=60)
    return p, w, s


def back(state, percent, readable=True, **k):
    # The app starts again. first(): what the printer reports then
    p = printer(weights=WEIGHTS)
    watching.LATE_WAITS = (0.1,)
    w = watcher()
    if readable:
        p.read_late = lambda task: p.state.update(weights=dict(WEIGHTS), weights_task=task, weights_name="x",
                                                  weights_fils={}) or True
    return p, w, lambda: step(p, w, gcode_state=state, mc_percent=percent, ams=unit(tray(0), *EMPTY, bits="1"), **{**JOB, **k})


def last_seen(hours):
    with db.session(write=True) as c:
        t = (datetime.now() - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
        log = json.loads(c.execute("SELECT log FROM seats").fetchone()[0])
        c.execute("UPDATE seats SET log=?", (json.dumps([[t, x[1], LEFT] for x in log]),))


for name, state, percent, hours, want in (("finished while off", "FINISH", 100, 2, (200, 80)),
                                          ("failed while off", "FAILED", 70, 0.1, (140, 86)),
                                          ("failed, 0 % reported", "FAILED", 0, 0.1, (120, 88)),
                                          ("too long ago", "FINISH", 100, 30, None)):
    p, w, s = start()
    last_seen(hours)
    p, w, first = back(state, percent)
    first()
    time.sleep(.5)
    x = prints()
    if want:
        ok(name, len(x) == 1 and round(x[0]["grams"]) == want[0] and round(spool(s)["remain_pct"]) == want[1], (x, spool(s)))
        gone = (datetime.now() - datetime.fromisoformat(x[0]["ts"])).total_seconds() / 3600 if x else 0
        ok(name + ": at the time it ended", abs(gone - (hours - LEFT / 60 if hours > 1 else 0)) < .05, x)
    else:
        ok(name, not x and spool(s)["remain_pct"] == 100, x)
    p, w, first = back(state, percent)
    first()
    first()
    time.sleep(.4)
    ok(name + ", another start: not twice", len(prints()) == (1 if want else 0), prints())
p, w, s = start()
step(p, w, gcode_state="FINISH", mc_percent=100)
p, w, first = back("FINISH", 100, readable=False)
first()
ok("booked before the restart: nothing again", len(prints()) == 1 and spool(s)["remain_pct"] == 80, prints())
LOCAL = dict(subtask_id="0", task_id="0")
p, w, s = start(**LOCAL)
p, w, first = back("FINISH", 100, **LOCAL)
first()
time.sleep(.5)
ok("a print without an id of its own", len(prints()) == 1 and spool(s)["remain_pct"] == 80, prints())
p, w, s = start()
p, w, first = back("FINISH", 100, subtask_id="78")
first()
time.sleep(.3)
ok("another print finished unseen: not this one", not prints(), prints())
p, w, s = start()
step(p, w, gcode_state="IDLE")
with db.session() as c:
    ok("cancelled: nothing is kept for later", not c.execute("SELECT 1 FROM seats").fetchone())


# a wrong guess found out late: only the print it was put in for is moved
def guessed(more=0, weighed=False):
    p, w, a = start()
    guess, real = new_spool(), new_spool(tray_uid=CHIP, remain_pct=100, **({"weighed": 1, "counted_since": "2020-01-01 00:00:00"}
            if weighed else {}))
    step(p, w, ams=unit({"id": "0"}, *EMPTY, bits="0"), gcode_state="PAUSE", mc_percent=60)
    step(p, w, ams=unit(tray(0), *EMPTY, bits="1"))
    put_in(SLOT, guess)
    step(p, w, gcode_state="RUNNING", mc_percent=70)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    for n in range(more):
        step(p, w, gcode_state="PREPARE", mc_percent=0, subtask_id=str(90 + n))
        step(p, w, gcode_state="RUNNING", mc_percent=50)
        step(p, w, gcode_state="FINISH", mc_percent=100)
    return p, w, a, guess, real


read_chip = lambda p, w: step(p, w, ams=unit(tray(0, CHIP, remain=92), *EMPTY, bits="1"))
p, w, a, guess, real = guessed()
read_chip(p, w)
ok("moved to the right spool", [x[0] for x in used(prints()[0])] == [a, real] and spool(guess)["remain_pct"] is None
   and spool(guess)["opened_at"] is None and spool(a)["remain_pct"] == 86, (prints(), spool(guess)))
p, w, a, guess, real = guessed(1)
read_chip(p, w)
ok("printed with it once more: no longer moved", [used(x)[-1][0] for x in prints()] == [guess, guess], prints())
p, w, a, guess, real = guessed()
with db.session() as c:
    amsmatch.unassign_ams(c, guess)
ok("taken out by hand: nobody's", [x[0] for x in used(prints()[0])] == [a, None] and spool(guess)["remain_pct"] is None,
   (prints(), spool(guess)))

done()
