"""A print that failed while PixxelSpool was off and is reported at 0 %: booked on the spool that was in, not on the one put in later."""
import time
from helper import begin, clear, done, new_spool, ok, printer, prints, spool, step, tray, unit, watcher
from filament_tool import watcher as watching

begin()
E4 = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
J = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
UA, UB = "AA" * 16, "BB" * 16
W = {"AMS 1 · Slot 1": 200}
for name, st, pc, swap, want in (("0 %, same spool", "FAILED", 0, 0, (88, 100)),
                                 ("60 %, spool changed after it", "FAILED", 60, 1, (88, 100)),
                                 ("0 %, spool changed after it", "FAILED", 0, 1, (88, 100)),
                                 ("finished, spool changed after it", "FINISH", 100, 1, (80, 100))):
    clear()
    p, w = printer(), watcher()
    a = new_spool(remain_pct=100, tray_uid=UA, weighed=1)
    b = new_spool(remain_pct=100, tray_uid=UB, weighed=1)
    p.file_weights = W
    watching.LATE_WAITS = (0.1,)
    step(p, w, gcode_state="IDLE", ams=unit(tray(0, UA), *E4, bits="1"))
    step(p, w, gcode_state="PREPARE", mc_percent=0, **J)
    step(p, w, gcode_state="RUNNING", mc_percent=60)
    p = printer()
    w = watcher()
    watching.LATE_WAITS = (0.1,)
    p.read_late = lambda task, p=p: (p.state.update(weights=dict(W), weights_task=task, weights_name="x", weights_fils={}), True)[1]
    step(p, w, gcode_state=st, mc_percent=pc, ams=unit(tray(0, UB if swap else UA), *E4, bits="1"), **J)
    for _ in range(40):
        got = (spool(a)["remain_pct"], spool(b)["remain_pct"])
        if got != (100, 100):
            break
        time.sleep(.1)
    ok(name, got == want and len(prints()) == 1, (got, prints()))

done()
