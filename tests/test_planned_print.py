"""Planned prints: they start by themselves at their time, and only when everything is as it should be."""
import sqlite3, time
from helper import Clock, Queue, done, notes, ok, refused
from filament_tool import db, planned, printqueue
from filament_tool.api import backups, control, printfiles, queue

rig = Queue()

entry, due, look = rig.entry, rig.due, rig.look


def state(**k):
    rig.report.update(k)


def why():
    return rig.last()[1][1]


def fresh(**k):
    rig.reset()
    return rig.plan(**k)


q = rig.add()
ok("ready without a time", entry(q)["ready"] == "p2", entry(q))
rig.plan(q)
e = entry(q)
ok("planned", e["start_at"] and e["clear"] is True and not e.get("ready") and e["start_in"] == 60 and e["end_in"] == 150
   and not e["mismatch"] and not e["late"], e)
ok("the button does not take it", refused(queue.start_next, "p2"))
q2 = rig.add()
ok("another one is up before", entry(q2)["ready"] == "p2" and entry(q2)["start_in"] == 0, entry(q2))
look()
ok("not before its time", not rig.sent)
due(q)
look()
ok("starts", len(rig.sent) == 1 and entry(q) is None and rig.last() == ("Planned print started: {0}", [rig.NAME]),
   (rig.sent, rig.last()))
look()
ok("once", len(rig.sent) == 1)
rig.reset()
q = rig.plan(rig.add(2))
due(q)
look()
ok("of two copies one, then without a time", len(rig.sent) == 1 and entry(q)["done"] == 1 and entry(q)["start_at"] is None,
   entry(q))
control.start_pending.clear()
control.queue_tried("p2", False)
ok("never began: waits again, without a time", entry(q)["done"] == 0 and entry(q)["start_at"] is None, entry(q))
q = fresh()
due(q)
look()
control.queue_tried("p2", False)
ok("the last copy back without a time", entry(q) and entry(q)["start_at"] is None and entry(q)["clear"] is None, entry(q))

# the build plate
q = fresh()
state(gcode_state="RUNNING", task_id="101", subtask_id="101")
look()
ok("a print began: no longer clear", entry(q)["clear"] is False and entry(q)["occupied"], entry(q))
ok("cannot be confirmed while printing", refused(rig.change, q, clear=True))
state(gcode_state="FINISH")
ok("finished: asks", entry(q)["clear"] is False and not entry(q)["occupied"], entry(q))
due(q)
look()
ok("not confirmed: no start", not rig.sent and why() == planned.NOT_CLEAR and entry(q)["start_at"] is None
   and entry(q)["ready"] == "p2", rig.last())
rig.plan(q)
state(task_id="102", subtask_id="102")
due(q)
look()
ok("a print nobody saw, the app was off", not rig.sent and why() == planned.NOT_CLEAR, rig.last())
rig.plan(q, clear=None)
ok("without the yes: not clear", entry(q)["clear"] is False, entry(q))
rig.change(q, clear=True)
ok("confirmed later", entry(q)["clear"] is True)
due(q)
look()
ok("then it starts", len(rig.sent) == 1, rig.last())
rig.reset()
state(gcode_state="RUNNING", mc_remaining_time=120)
q = rig.plan()
ok("planned while printing: not clear, late", entry(q)["clear"] is False and entry(q)["late"] is True, entry(q))
due(q)
look()
ok("busy: no start", not rig.sent and why() == "The printer is still printing", rig.last())

# "Don't show again": the question comes back once something was printed since the last yes
said = lambda: next(p["said_empty"] for p in queue.view()["printers"] if p["id"] == "p2")
rig.reset()
state(task_id="201", subtask_id="201")
q = rig.plan(now=False, asked=False)
ok("never confirmed: the silent yes does not count", entry(q)["clear"] is False and not said(), entry(q))
rig.change(q, clear=True)
ok("confirmed", entry(q)["clear"] is True and said())
q2 = rig.plan(now=False, asked=False)
ok("the next one without the question", entry(q2)["clear"] is True, entry(q2))
state(task_id="202", subtask_id="202")
ok("something was printed", not said() and entry(q2)["clear"] is False, entry(q2))
q3 = rig.plan(now=False, asked=False)
ok("not without the question now", entry(q3)["clear"] is False, entry(q3))
q3 = rig.plan(now=False, asked=True)
ok("asked: clear, and remembered", entry(q3)["clear"] is True and said(), entry(q3))
rig.reset()

# filament, connection, time
q = fresh()
rig.ams["tray"][0]["tray_color"] = "FF0000FF"
ok("wrong color shows", entry(q)["mismatch"] is True)
due(q)
look()
ok("wrong color: no start", not rig.sent and why() == planned.NO_MATCH, rig.last())
q = fresh()
rig.online(False)
due(q)
look()
ok("out of reach: waits", not rig.sent and entry(q)["start_at"])
rig.online()
look()
ok("back: starts", len(rig.sent) == 1, rig.last())
q = fresh()
rig.online(False)
due(q)
look()
due(q, 700)
look()
ok("out of reach too long", not rig.sent and why() == "Printer is not connected" and entry(q)["start_at"] is None, rig.last())
q = fresh()
due(q, 3600)
look()
ok("was off at that time: never late", not rig.sent and why() == planned.MISSED, rig.last())
q = fresh()
rig.change(q, printer=None)
ok("for any printer: no time", entry(q)["start_at"] is None)
rig.plan(q)
rig.change(q, printer="p2")
ok("same printer: stays", entry(q)["start_at"])
rig.change(q, start_at=None)
ok("removed", entry(q)["start_at"] is None)
for name, at in (("past", time.time() - 5), ("in a month", time.time() + 30 * 86400), ("text", "x"), ("no number", float("nan"))):
    ok("refused: " + name, refused(rig.change, q, start_at=at, on="p2"))
OFF = "Turn on advanced control in the options first"
rig.signin.adv_why = lambda: OFF
ok("needs advanced control", refused(rig.plan, q) and entry(q)["start_at"] is None)
rig.signin.adv_why = lambda: ""
rig.plan(q)
due(q)
rig.signin.adv_why = lambda: OFF
look()
ok("switched off meanwhile", not rig.sent and why() == OFF, rig.last())
rig.signin.adv_why = lambda: ""
q = fresh()
with db.session(write=True) as c:
    printqueue.printer_gone(c, "p2")
ok("printer removed", rig.sql("SELECT start_at,printer FROM queue") == [(None, None)])

# out of sight: a printer in LAN mode has no number for its prints, the same file printed meanwhile looks like the one before
LOCAL = dict(task_id="0", subtask_id="0", subtask_name="X")
clock = Clock(running=True)
planned.time = printqueue.time = control.time = printfiles.time = clock


def go_on(times):
    for _ in range(times):
        clock.go(15)
        planned.tick()


def local(**k):
    rig.reset()
    state(**{**LOCAL, **k})
    return rig.plan()


STARTED = ("Planned print started: {0}", [rig.NAME])
NEVER = ("Planned print not started: {0}. {1}", [rig.NAME, "The printer did not begin to print"])
q = local()
go_on(80)
due(q)
look()
ok("in sight all along: starts", len(rig.sent) == 1 and notes() == [STARTED], notes())
q = local(subtask_name="", gcode_state="IDLE")
go_on(80)
due(q)
look()
ok("just switched on, nothing printed yet: starts", len(rig.sent) == 1 and notes() == [STARTED], notes())
q = local()
rig.online(False)
look()
clock.go(600)
rig.online()
due(q)
look()
ok("ten minutes out of sight: no start", not rig.sent and why() == planned.NOT_CLEAR, rig.last())
kept = []
for down in (60, 150, planned.GAP_S + 60):  # the app restarts: the last look is stored
    q = local()
    go_on(20)
    clock.go(down)
    planned.tick()
    kept.append(entry(q)["clear"])
ok("a short restart keeps the yes, a long one does not", kept == [True, True, False], kept)
q = local()
rig.sql("UPDATE queue SET seen=seen-150")
look()
clear, seen = rig.sql("SELECT clear,seen FROM queue")[0]
ok("the yes is carried on with every look", clear == "local::X" and clock.time() - seen < 5, (clear, seen))

# the printer is back just between the two looks, after nine minutes
q = local()
planned.tick()
due(q)
rig.online(False)
look()
clock.go(540)
due(q, 550)
first_look = planned._look


def back_now(*a):
    r = first_look(*a)
    rig.online()
    return r


planned._look = back_now
look()
planned._look = first_look
ok("back in the middle of a look: no start", not rig.sent and why() == planned.NOT_CLEAR, rig.last())

# sent, but the printer does not begin
q = local()
due(q)
look()
go_on(400)
ok("never began: once told, without a time", len(rig.sent) == 1 and notes() == [STARTED, NEVER] and entry(q)["start_at"] is None
   and entry(q)["clear"] is None, (notes(), entry(q)))
q = local()
due(q)
look()
clock.go(20)
state(gcode_state="RUNNING")
go_on(160)
state(gcode_state="FINISH")
control.queue_tried("p2", True)
planned.tick()
queue.view()
ok("it printed: nothing more to tell", len(rig.sent) == 1 and notes() == [STARTED], notes())
q = local()
q2 = rig.add()
due(q)
look()
clock.go(100)
rig.plan(q2)
ok("another one planned after a start without an answer", notes() == [STARTED, NEVER] and entry(q)["start_at"] is None
   and entry(q2)["clear"] is True, (notes(), entry(q2)))
q = local()
q2 = rig.plan()
rig.online(False)
planned.tick()
clock.go(600)
rig.online()
rig.change(q2, clear=True)
planned.tick()
due(q)
look()
ok("said anew for one entry: the other one does not start on the strength of it", not rig.sent and why() == planned.NOT_CLEAR,
   rig.last())

# databases
c = sqlite3.connect(":memory:")
c.row_factory = sqlite3.Row
c.execute("CREATE TABLE queue (id INTEGER PRIMARY KEY, pos REAL, sha TEXT, plate INTEGER, printer TEXT, copies INTEGER, done INTEGER, prefer TEXT, added TEXT)")
printqueue.ensure(c)
ok("a queue from before", printqueue.planned(c) == [])
q = fresh()
f = db.backup("t")
backups._restore({"inventory.db": open(f, "rb").read()})
ok("a restored backup starts nothing", rig.sql("SELECT COUNT(*),SUM(start_at IS NOT NULL) FROM queue") == [(1, 0)])

done()
