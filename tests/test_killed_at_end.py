"""PixxelSpool is ended (update, power cut) in the moment a print is over: the print is booked at the next start, once."""
import threading
from types import SimpleNamespace
from helper import begin, clear, done, new_spool, notes, ok, printer, prints, put_in, spool, step, tray, unit, watcher
from filament_tool import db, homeassistant, stats, watcher as watcher_module
from filament_tool.api import control

begin(meters={"p1": "sensor.x"})
control.queue_tried = lambda *a: None
homeassistant.read_energy = lambda e, timeout=5: 10.0
SLOT = "AMS 1 · Slot 1"
AMS = unit(tray(0), {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1")


class Killed(BaseException):
    pass


def go(name, module, what, before, job):
    clear()
    p, w = printer("p1", weights={SLOT: 200}), watcher()
    s = new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=AMS)
    put_in(SLOT, s)
    step(p, w, gcode_state="PREPARE", mc_percent=0, **job)
    step(p, w, gcode_state="RUNNING", mc_percent=60)
    real = getattr(module, what)

    def kill(*a, **k):
        if not before:
            real(*a, **k)
        raise Killed
    setattr(module, what, kill)
    try:
        step(p, w, gcode_state="FINISH", mc_percent=100)
        ok(name + ": it was ended there", False)
    except Killed:
        pass
    setattr(module, what, real)
    for _ in range(2):      # started again, and once more
        p, w = printer("p1", weights={SLOT: 200}), watcher()
        p.state.update(weights={SLOT: 200}, weights_task=job["subtask_id"] if job["subtask_id"] != "0" else "local::x", weights_name="x")
        step(p, w, gcode_state="FINISH", mc_percent=100, ams=AMS, **job)
        step(p, w, gcode_state="FINISH", mc_percent=100)
    x = prints()
    ok(name + ": booked once", len(x) == 1 and x[0]["grams"] == 200 and spool(s)["remain_pct"] == 80, (x, spool(s)))
    with db.session() as c:
        ok(name + ": nothing left behind", not c.execute("SELECT 1 FROM seats").fetchone())


for job in (dict(subtask_id="77"), dict(subtask_id="0", task_id="0")):
    job = dict(job, subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
    n = "cloud" if job["subtask_id"] != "0" else "LAN"
    go(n + ", while the meter is asked", homeassistant, "read_energy", True, job)
    go(n + ", before it is booked", stats, "record_print", True, job)
    go(n + ", in the middle of booking", stats, "record_print", False, job)

# ended while it still tries to read the print file: said at the next start, once
clear()
p, w = printer("p1"), watcher()
watcher_module.threading = SimpleNamespace(Thread=lambda **k: SimpleNamespace(start=lambda: None))     # the attempts never come to an end
step(p, w, gcode_state="IDLE", ams=AMS)
step(p, w, gcode_state="PREPARE", mc_percent=0, subtask_id="78", subtask_name="y", gcode_file="y.3mf", mapping=[0], plate_idx=1)
step(p, w, gcode_state="RUNNING", mc_percent=60)
step(p, w, gcode_state="FINISH", mc_percent=100)
watcher_module.threading = threading
told = lambda: [n for n in notes() if "could not be read" in n[0]]
ok("booked without amounts, not said yet", [x["note"] for x in prints()] == ["file"] and not told(), (prints(), notes()))
for _ in range(2):
    w = watcher()
    w.check = lambda: (_ for _ in ()).throw(Killed())
    try:
        w.run()
    except Killed:
        pass
    ok("said after the start, once", [n[1] for n in told()] == [["y"]], notes())

done()
