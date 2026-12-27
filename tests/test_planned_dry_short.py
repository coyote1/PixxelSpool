"""The drying before a planned print ends early: said, and done again when another planned print was the reason."""
import json, threading
from helper import Clock, Queue, done, notes, ok
from filament_tool.api import control, printfiles

rig = Queue()
clock = rig.planned.time = control.time = Clock()
HOUR = 3600
state = lambda q: rig.entry(q)["dry"]
short = lambda: [a for t, a in notes() if t == "The drying before the planned print ended early: {0}"]


def look(minutes=1):
    clock.go(minutes * 60)
    if rig.ams["dry_time"]:
        rig.ams["dry_time"] = max(0, rig.ams["dry_time"] - minutes)
    rig.look()


def stopped():
    """Waits for the command that stops a drying."""
    for x in threading.enumerate():
        if x.name == "planned-dry-stop":
            x.join(5)


def drying(copies=1, **k):
    """It dries for 8 hours for this print since a minute."""
    rig.reset()
    q = rig.plan(rig.add(copies), ahead=8 * HOUR + 640, dry=8, **k)
    look()
    assert [x[0] for x in rig.told] == ["dry"], rig.told
    return q


# two planned prints from one AMS
rig.reset()
a, b = rig.plan(ahead=65 * 60), rig.plan(ahead=9 * HOUR, dry=8)
look(51)
ok("it dries for the second one", [x[0] for x in rig.told] == ["dry"] and state(b)["on"], rig.told)
look(14)
ok("the first one is due: stopped", [x[0] for x in rig.told] == ["dry", "dry_stop"] and not rig.sent, rig.told)
ok("it does not say it was dried", state(b).get("from") and "on" not in state(b), state(b))
look(1)
ok("the first one prints, nothing dries before", len(rig.sent) == 1 and len(rig.told) == 2, (rig.sent, rig.told))
rig.report.update(gcode_state="RUNNING", task_id="101", subtask_id="101")
look(60)
ok("not while it prints", len(rig.told) == 2, rig.told)
rig.report.update(gcode_state="FINISH")
look()
again = [x for x in rig.told if x[0] == "dry"]
ok("dries again for the time left", len(again) == 2 and again[1][1]["hours"] == 6 and state(b)["on"], again)
ok("no message about it", not short(), notes())
look(1)
rig.queue.queue_remove(b)
stopped()
ok("removed: this drying stops as well", rig.told[-1][0] == "dry_stop", rig.told)

# the same, but the first one prints until it is too late to dry
rig.reset()
a, b = rig.plan(ahead=5 * HOUR), rig.plan(ahead=9 * HOUR, dry=8)
look(51)
look(249)
look(1)
rig.report.update(gcode_state="RUNNING", task_id="101", subtask_id="101")
look(180)
ok("no time left: how long it dried", 240 <= state(b).get("short", 0) <= 250 and len(short()) == 1, (state(b), notes()))

# stopped by somebody at the printer
q = drying()
look(60)
rig.ams["dry_time"] = 0
look()
ok("a single look says nothing", not short() and "short" not in state(q), state(q))
look()
ok("stopped at the printer: noted and said once", state(q).get("short") in (60, 61, 62) and len(short()) == 1, (state(q), notes()))
look(30)
ok("not switched on again against it", len(rig.told) == 1 and len(short()) == 1, rig.told)

q = drying()
look(470)
rig.ams["dry_time"] = 0
look()
look()
ok("a few minutes less: dried", state(q)["on"] is False and not short(), (state(q), notes()))

q = drying()
rig.online(False)
rig.ams["dry_time"] = 0
look(60)
look()
st = json.loads(rig.sql("SELECT dry_st FROM queue")[0][0])
ok("out of reach: not known", not short() and "short" not in st, st)


# a copy of it started by hand
def by_hand(q):
    printfiles.send_print(rig.file, {"printer": "p2", "plate": 1, "slots": {"1": 0}, "queue": q})
    stopped()


q = drying()
by_hand(q)
ok("the only copy by hand: nothing dries on", len(rig.sent) == 1 and rig.told[-1][0] == "dry_stop" and rig.entry(q) is None, rig.told)
q = drying(copies=2)
at = rig.entry(q)["start_at"]
by_hand(q)
e = rig.entry(q)
ok("one of two: nothing dries on", rig.told[-1][0] == "dry_stop", rig.told)
ok("the other one keeps its time", e and e["start_at"] == at and e["done"] == 1 and e["dry"].get("from"), e)
ok("its build plate has to be confirmed again", not e["clear"] and rig.sql("SELECT clear FROM queue") == [(None,)], e)
q = drying(copies=2)
rig.printer.start_print = lambda *a: {"ok": False, "reason": "no"}
try:
    by_hand(q)
except Exception:
    pass
e = rig.entry(q)
ok("refused: it dries on for its time", len(rig.told) == 1 and e["done"] == 0 and e["start_at"] and e["dry"].get("on"), (rig.told, e))
done()
