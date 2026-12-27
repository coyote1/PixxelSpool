"""The same file is started again (cancelled, other slot chosen) while its first reading from the printer still runs."""
import threading
import time
from helper import begin, done, ok, report, tray, unit
from filament_tool import bambu, live, printerfiles
from filament_tool.api import machines

begin()
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "code": "12345678", "on": True}
S1, S2 = "AMS 1 · Slot 1", "AMS 1 · Slot 2"
AMS = unit(tray(0), tray(1), {"id": "2"}, {"id": "3"}, bits="3")
JOB = dict(subtask_id="0", task_id="0", subtask_name="x", gcode_file="x.3mf", plate_idx=1)


def go(name, done_in):
    going, asked = threading.Event(), []

    def slow(cfg, n, plate, mapping, info=None, **k):
        asked.append(list(mapping))
        if len(asked) == 1:         # a big file: it takes until the second print runs
            going.wait(10)
        info["minutes"] = 60
        return {bambu._map_name(int(mapping[0])): 50}
    printerfiles.job_weights = slow
    p = bambu.BambuThread("t1", machines._bambu_changed)
    p._serial, p.state, p.fresh = "", {"status": "connected"}, True
    live.printers.clear()
    live.printers["t1"] = p
    report(p, gcode_state="IDLE", ams=AMS)
    report(p, gcode_state="RUNNING", mc_percent=0, mc_remaining_time=60, mapping=[0], **JOB)
    report(p, gcode_state="FAILED", mc_percent=0)
    report(p, gcode_state="PREPARE", mapping=[1], **JOB)
    if done_in == "PREPARE":
        going.set()
        time.sleep(.1)
        report(p, bed_temper=50)
    report(p, gcode_state="RUNNING", mc_percent=0, mc_remaining_time=60)
    going.set()
    for i in range(20):
        report(p, mc_percent=1 + i)
        time.sleep(.02)
    ok(name, p.state.get("weights") == {S2: 50} and not p.state.get("weights_from") and asked[-1] == [1], (p.state.get("weights"), asked))


go("read when the second one prints: its slot counts", "RUNNING")
go("read while the second one prepares: its slot counts", "PREPARE")
done()
