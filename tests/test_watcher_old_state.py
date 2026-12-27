"""The watcher after a long gap: what is known from before is not taken for news. And "spool ran out" opens the spool of the
printer that says so."""
from helper import Clock, begin, clear, done, new_spool, ok, printer, prints, put_in, step, tray, unit, watcher
from filament_tool import amsmatch, db, hms
from filament_tool import watcher as wm
from filament_tool.api import ams

begin()
AMS = unit(tray(0))
clock = wm.time = Clock()
p, w, i = printer("t1", {"AMS 1 · Slot 1": 100.0}), watcher(), new_spool()
step(p, w, gcode_state="IDLE", ams=AMS)
put_in("AMS 1 · Slot 1", i)
job = lambda n: dict(ams=AMS, subtask_name=f"Part {n}", subtask_id=str(n), task_id=str(n))
step(p, w, gcode_state="PREPARE", mc_percent=0, **job(1))
step(p, w, gcode_state="RUNNING", mc_percent=30, **job(1))
p.state["status"], p.fresh = "offline", False
clock.go(6 * 3600)
p.state["status"] = "connected"      # connected again, the first report is still on its way
w._printer("t1", p)
ok("nothing booked from the old state", prints() == [], prints())
p.fresh = True
step(p, w, gcode_state="RUNNING", mc_percent=20, **job(2))
ok("the end of the first one is not known", not [x for x in prints() if x["name"] == "Part 1"], prints())

clear()
hms._texts = lambda dev, lang: {"hms": {"0700200000020001": "The filament in the AMS slot ran out."}, "err": {}}
a, b, w = printer("a", {"AMS 1 · Slot 1": 50.0}), printer("b", {"AMS 1 · Slot 1": 50.0}, alone=False), watcher()
i = new_spool()
for p in (a, b):
    step(p, w, gcode_state="IDLE", ams=AMS, hms=[], print_error=0)
with db.session() as c:
    amsmatch.assign_ams(c, next(t for t in ams.view("a") if t["name"] == "AMS 1 · Slot 1"), i)
for n, p in enumerate((a, b)):
    j = dict(ams=AMS, subtask_name=f"Part {p.pid}", subtask_id=str(50 + n), task_id=str(50 + n))
    step(p, w, gcode_state="PREPARE", mc_percent=0, **j)
    step(p, w, gcode_state="RUNNING", mc_percent=30, **j)
    step(p, w, gcode_state="PAUSE", mc_percent=40, hms=[{"attr": 0x07002000, "code": 0x00020001}], **j)
with db.session() as c:
    links = [r[0] for r in c.execute("SELECT link FROM notices WHERE link LIKE 'spool:%' OR link LIKE 'url:%' ORDER BY id")]
ok("the known spool", links and links[0] == f"spool:{i}", links)
ok("not for the other printer", len(links) == 2 and links[1].startswith("url:"), links)
done()
