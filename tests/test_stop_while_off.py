"""The print stopped while PixxelSpool was off (the power was gone: both start again, and the print waits for an answer): told at the
first look, once. Not what was told before the start, and not for a printer that was only just added."""
from helper import Clock, begin, clear, done, ok, printer, step, tray, unit, watcher
from filament_tool import hms, push
from filament_tool import watcher as W
import time

begin()
hms._texts = lambda dev, lang: {"hms": {}, "err": {"07008003": "Failed to feed the filament."}}
said = []
push.notify = lambda kind, title, *a, **k: said.append(title.split(":")[0])
ERR = 0x07008003


def again():
    """Started anew, a second later."""
    global w
    clock.go(60)
    w = watcher()
    w._since = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(clock.time() + 1))


def look(**k) -> list:
    said.clear()
    step(p, w, **k)
    return list(said)


for number in ("7", "0"):
    def begun(known: bool = True):
        global clock, p, w
        clear()
        W.time = clock = Clock()
        p, w = printer(), watcher()
        job = dict(mc_percent=45, layer_num=45, total_layer_num=100, print_error=0, subtask_name="Vase", task_id=number, subtask_id=number, ams=unit(tray(0)))
        if known:
            look(gcode_state="IDLE", mc_percent=0, print_error=0)
            look(gcode_state="RUNNING", **{**job, "mc_percent": 5})
            look(gcode_state="RUNNING", **job)
        return job

    begun()
    again()
    ok("stopped while it was off", look(gcode_state="PAUSE") == ["Print paused"], said)
    again()
    ok("started once more: not again", look() == [], said)
    begun()
    look(gcode_state="PAUSE")
    again()
    ok("told before the start", look() == [], said)
    begun()
    look(gcode_state="PAUSE", print_error=ERR)
    look(print_error=0)
    again()
    ok("told with its error before the start", look() == [], said)
    begun()
    again()
    ok("with an error: only that", look(gcode_state="PAUSE", print_error=ERR) == ["Printer error {0}"], said)
    job = begun(known=False)
    ok("a printer that is new here", look(gcode_state="PAUSE", **job) == [], said)
done()
