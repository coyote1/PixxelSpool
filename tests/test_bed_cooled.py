"""“Take out the print”: the second message when the bed has cooled down, and the time it takes, learned from the prints before."""
import time
from helper import AT_ONCE, begin, done, mock_printer, ok
from filament_tool import bambu, bedcool, db, push
from filament_tool.watcher import Watcher
from filament_tool.api import messages, queue

begin(lang="de", language="de")
sent = []
push.send = lambda t, b="", *a, **k: sent.append((t, b)) or {"sent": 1, "failed": 0}
push.threading = AT_ONCE
push._save({"subs": [{"id": "x", "endpoint": "https://x", "keys": {}}]})
ok("off at first", "takeoff" not in push.kinds())
t = mock_printer("p2")
printers = {"p2": t}
bambu.name_of = lambda p: "A1"
next_up = [""]
queue.queue_next = lambda pid: next_up[0]


def watcher():
    return Watcher(lambda: dict(printers), lambda p: "", lambda: None, lambda p: None, lambda: None)


w = watcher()
number = [0]


def report(**k):
    t.raw.setdefault("print", {}).update(k)
    t._changed()
    w._printer("p2", t)
    w._beds()


clock = [0.0]
rt, rm = time.time, time.monotonic
bedcool.time = type("T", (), {"time": staticmethod(lambda: rt() + clock[0]), "monotonic": staticmethod(lambda: rm() + clock[0])})


def later(s, **k):  # time goes by, looked at every minute
    while s > 0:
        clock[0] += min(60, s)
        s -= 60
        w._beds()
    if k:
        report(**k)


def a_print(end="FINISH", bed=60):
    number[0] += 1
    report(gcode_state="RUNNING", subtask_name=f"Part{number[0]}", gcode_file="plate_1.gcode", task_id=str(100 + number[0]),
           subtask_id=str(100 + number[0]), mc_percent=50, bed_temper=60)
    sent.clear()
    report(gcode_state=end, mc_percent=100 if end == "FINISH" else 50, bed_temper=bed)


rows = lambda q="secs IS NOT NULL": [r[0] for r in db.connect().execute("SELECT secs FROM cooldowns WHERE " + q)]
bell = lambda: db.connect().execute("SELECT title,args FROM notices WHERE hidden=0 ORDER BY id DESC LIMIT 1").fetchone()
FIRST = lambda: ("✅ Druck fertig", f"Part{number[0]}")
SECOND = lambda x=" · Bett ist abgekühlt": ("❄️ Druck entnehmen", f"Part{number[0]}" + x)
a_print()
ok("off: finished at once", sent == [FIRST()], sent)
later(1500, bed_temper=34)
ok("off: no second one, but learned", len(sent) == 1 and len(rows()) == 1 and 1490 < rows()[0] < 1510, (sent, rows()))
push.set_kinds(push.KINDS)
a_print()
ok("on: finished at once, no time yet", sent == [FIRST()], sent)
later(1600, bed_temper=36)
ok("36: waits", len(sent) == 1)
report(bed_temper=35)
ok("35: second one", sent[1:] == [SECOND()], sent)
report(bed_temper=30)
ok("only once", len(sent) == 2)
a_print()
later(1700, bed_temper=35)
ok("three learned", len(rows()) == 3, rows())
a_print()
ok("time in the first one", sent == [(FIRST()[0], FIRST()[1] + " · Bett kühl in etwa 25 min")], sent)
ok("not in the bell", "25" not in bell()["title"] + bell()["args"])
later(1500, bed_temper=33)
a_print(bed=100)
ok("other temperature: no time", sent == [FIRST()], sent)
later(60)
a_print("FAILED")
ok("failed: one, at once", len(sent) == 1 and rows("secs IS NULL") == [], sent)
later(3000, bed_temper=20)
ok("failed: no second one", len(sent) == 1)
next_up[0] = ("Holder.gcode.3mf", "")
a_print()
ok("queue: not at once, in the bell", len(sent) == 1 and "Holder" in bell()["args"], sent)
later(1500, bed_temper=34)
ok("queue: in the second one", sent[1:] == [SECOND(" · Bett ist abgekühlt · Als Nächstes: Holder")], sent)
push.set_kinds([k for k in push.KINDS if k != "takeoff"])
a_print()
ok("queue, switched off: at once as before", len(sent) == 2 and "Holder" in sent[1][1], sent)
later(1500, bed_temper=34)
ok("... and nothing later", len(sent) == 2, sent)
push.set_kinds(push.KINDS)
next_up[0] = ""
a_print()
n = len(rows())
report(gcode_state="RUNNING", task_id="900", subtask_id="900", subtask_name="New", mc_percent=1)
later(3000)
ok("next print starts: no second one, not learned", len(sent) == 1 and len(rows()) == n and rows("secs IS NULL") == [], sent)
a_print(bed=30)
ok("bed cool already: one is enough", sent == [FIRST()] and rows("secs IS NULL") == [], sent)
later(300)
ok("... stays so", len(sent) == 1)
t.raw["print"]["bed_target_temper"] = 0
a_print()
later(7100)
ok("warm room: waits", len(sent) == 1)
later(200)
ok("warm room: after 2 h without 'cooled'", sent[1:] == [SECOND("")], sent)
a_print()
report(bed_target_temper=60)
later(7400)
ok("bed heated: nothing", len(sent) == 1 and rows("secs IS NULL") == [], sent)
report(bed_target_temper=0)
a_print()
n = len(rows())
t.state["status"] = "disconnected"
later(1300)
ok("printer off: waits", len(sent) == 1, sent)
later(500)
ok("printer off: when it should be cool", sent[1:] == [SECOND("")] and len(rows()) == n, sent)
t.state["status"] = "connected"
a_print()
n = len(rows())
t.state["status"] = "disconnected"
later(400)
t.state["status"] = "connected"
later(900, bed_temper=34)
ok("gap: comes, not learned", sent[1:] == [SECOND()] and len(rows()) == n, (sent, len(rows()), n))
a_print()
n = len(rows())
w = watcher()
later(600)
ok("restart: waits", len(sent) == 1)
report(bed_temper=30)
ok("restart: comes, not learned", sent[1:] == [SECOND()] and len(rows()) == n, sent)
a_print()
clock[0] += 13 * 3600
w._beds()
ok("half a day later: dropped", len(sent) == 1 and rows("secs IS NULL") == [], sent)
for i in range(22):
    a_print()
    later(1500, bed_temper=34)
ok("20 kept", len(rows()) == 20, len(rows()))
bambu.name_of = lambda p: "A1"
w.get_pname = lambda p: "A1"
a_print()
later(1500, bed_temper=34)
ok("several printers", sent[1] == ("❄️ Druck entnehmen (A1)", SECOND()[1]), sent)
a_print()
w.get_pname = lambda p: ""
w.forget("p2")
ok("printer removed: all gone", rows("1=1") == [])
later(1500)
ok("... and quiet", len(sent) == 1, sent)
s = messages.push_kinds({"kinds": ["takeoff"]})
ok("api", s["kinds"] == ["takeoff"] and "cool" not in s, s)
a_print(bed=30)
ok("only the second one wanted, bed cool: comes", sent == [SECOND()], sent)
push._save({})
a_print()
later(1500, bed_temper=30)
ok("no phone: nothing", sent == [])

done()
