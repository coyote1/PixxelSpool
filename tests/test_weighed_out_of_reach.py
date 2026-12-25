"""The printer is out of reach while its print ends, and the spool is weighed: the print is in that weight already."""
import time
from datetime import datetime
from helper import Clock, begin, clear, done, new_spool, ok, printer, prints, put_in, spool, step, tray, unit, watcher as new_watcher
from filament_tool import db, watcher

begin()


class Wall(Clock):
    def strftime(self, f, t=None):
        return time.strftime(f, t or time.localtime(self.time()))


class Day(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls.fromtimestamp(clock.time())


clock = watcher.time = Wall()
watcher.datetime = Day
EMPTY = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
SLOT = "AMS 1 · Slot 1"
JOB = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
HALF = 1800


def rest(weighed, rest_g, end="FINISH", percent=100, left=60, restart=False, back=3 * 3600):
    """200 g; at 50 % the printer goes out of reach with so many minutes left. It is back 3 hours later. What is left in %."""
    clear()
    clock.off = -6 * 3600
    p, w = printer(weights={SLOT: 200}), new_watcher()
    s = new_spool(remain_pct=100, weighed=1)
    step(p, w, gcode_state="IDLE", ams=unit(tray(0), *EMPTY, bits="1"))
    put_in(SLOT, s)
    step(p, w, gcode_state="PREPARE", mc_percent=0, **JOB)
    clock.go(3600)
    step(p, w, gcode_state="RUNNING", mc_percent=50, mc_remaining_time=left)
    p.state["status"] = "error"
    clock.go(weighed)
    with db.session(write=True) as c:
        c.execute("UPDATE spools SET remain_pct=?, measured_at=? WHERE id=?", (rest_g / 10, clock.strftime("%Y-%m-%d %H:%M:%S"), s))
    clock.go(back - weighed)
    if restart:
        p = printer(weights={SLOT: 200})
        watcher.LATE_WAITS = (0.1,)
        w = new_watcher()
        p.read_late = lambda task: p.state.update(weights={SLOT: 200}, weights_task=task, weights_name="x", weights_fils={}) or True
        step(p, w, gcode_state=end, mc_percent=percent, ams=unit(tray(0), *EMPTY, bits="1"), **JOB)
    p.state["status"] = "connected"
    step(p, w, gcode_state=end, mc_percent=percent, mc_remaining_time=0)
    time.sleep(.5 if restart else 0)
    ok("booked once", [round(x["grams"]) for x in prints()] == [round(2 * percent)], prints())
    return spool(s)["remain_pct"]


got = rest(3 * HALF, 800)
ok("weighed after its end: nothing comes off again", got == 80, got)
got = rest(3 * HALF, 800, restart=True)
ok("... also when PixxelSpool was restarted meanwhile", got == 80, got)
got = rest(HALF, 850)
ok("weighed while it still printed: the rest comes off", got == 80, got)
got = rest(3 * HALF, 850, "FAILED", 75)
ok("cancelled, weighed after that", got == 85, got)
got = rest(3 * HALF, 800, left=0)
ok("how long it takes was not known: spread over the whole time, as before", 75 <= got < 80, got)
got = rest(600, 900 - 16.7, back=1200)
ok("back sooner than it could be over: up to then", 79 < got < 84, got)
done()
