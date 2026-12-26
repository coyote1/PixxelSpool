"""Reports in an order nobody expects: the same file once more while nobody looked, a restart in the middle, two spools empty in one
print, a percentage that is still that of the print before. Every gram is booked once, on the right spool, or the bell says so."""
import time
from helper import Clock, begin, clear, done, new_spool, notes, ok, printer, prints, put_in, spool, step, tray, unit, used, watcher
from filament_tool import bambu, watcher as watching

begin()
UNSEEN = "PixxelSpool did not see how {0} ended, so it is not booked. Please check what is left on your spools."
unseen = lambda: sum(n[0] == UNSEEN for n in notes())
E = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
ONE = unit(tray(0), *E, bits="1")
FILE = dict(subtask_name="Vase", gcode_file="Vase.3mf", plate_idx=1, mapping=[0])
LAN, CLOUD = dict(subtask_id="0", task_id="0", job_id="7", **FILE), dict(subtask_id="5", task_id="5", **FILE)
S1, S2, S3 = (f"AMS 1 · Slot {i}" for i in (1, 2, 3))
watching.time = bambu.time = clock = Clock(running=True)


def start(job, weights=None):
    clear()
    p, w = printer(weights=weights or {S1: 100}), watcher()
    s = new_spool(remain_pct=100, weighed=1)
    step(p, w, gcode_state="IDLE", ams=ONE)
    put_in(S1, s)
    p._map_at = clock.time()        # said just now, as when it comes over MQTT
    step(p, w, gcode_state="PREPARE", mc_percent=0, **job)
    return p, w, s

# ------------------------------------------------------------ the same file runs once more, the end of the first one was not seen
NEXT = dict(subtask_id="6", task_id="6", **FILE)
for how in ("off", "gap"):
    for what, job, after, far, want in (("the same file again, without an id", LAN, LAN, 10, 1), ("... with an id of its own, further than the first", CLOUD, NEXT, 80, 1),
                                        ("the same print goes on", LAN, LAN, 80, 0), ("... it has an id", CLOUD, CLOUD, 80, 0), ("... one percent back", LAN, LAN, 59, 0)):
        p, w, s = start(job)
        step(p, w, gcode_state="RUNNING", mc_percent=60)
        clock.go(3600)
        if how == "off":
            p, w = printer(weights={S1: 100}), watcher()
        step(p, w, gcode_state="RUNNING", mc_percent=far, ams=ONE, **after)
        step(p, w, gcode_state="RUNNING", mc_percent=far + 5)
        step(p, w, gcode_state="FINISH", mc_percent=100)
        ok(f"{how}: {what}", unseen() == want and [used(x) for x in prints()] == [[(s, 100)]] and spool(s)["remain_pct"] == 90, (notes(), prints(), spool(s)))
p, w, s = start(LAN)
step(p, w, gcode_state="RUNNING", mc_percent=60)
step(p, w, gcode_state="RUNNING", mc_percent=20)
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("the percentage jumps back while the printer is there: one print", not unseen() and len(prints()) == 1 and spool(s)["remain_pct"] == 90, (notes(), prints()))

watching.time = bambu.time = time
done()
