"""An error of the printer after the end of a print: the printer goes on naming that print, so the same error days later was not told."""
from helper import Clock, begin, clear, done, notes, ok, printer, step, tray, unit, watcher
from filament_tool import hms
from filament_tool import watcher as W

begin()
hms._texts = lambda dev, lang: {"hms": {"0300010000010001": "The heatbed temperature is abnormal."}, "err": {}}
ERR, NONE = [{"attr": 0x03000100, "code": 0x00010001}], []
H = 3600
errors = lambda: [n for n in notes() if "heatbed" in str(n)]


def after(restart: bool, **job) -> list:
    """How often the error is told: in the print, again soon after, 13 hours later, and once more while it stands."""
    clear()
    W.time = clock = Clock()
    p, w = printer(), watcher()
    out = []

    def go(hours=0.0, **k):
        clock.go(hours * H)
        step(p, w, **k)
        out.append(len(errors()))
    step(p, w, gcode_state="IDLE", mc_percent=0, hms=NONE, ams=unit(tray(0)))
    step(p, w, gcode_state="RUNNING", mc_percent=10, total_layer_num=90, **job)
    go(hms=ERR)
    go(.1, hms=NONE)
    go(.1, hms=ERR)
    go(.1, hms=NONE)
    go(20, mc_percent=60)           # a long print: still once
    go(.1, hms=ERR)
    go(.1, hms=NONE)
    go(.1, gcode_state="FINISH", mc_percent=100)
    if restart:
        w = watcher()
        step(p, w, hms=NONE)
    go(13)
    go(13)
    go(.1, hms=ERR)         # days later, the printer still names the print
    go(1, hms=ERR)
    go(.1, hms=NONE)
    go(.1, hms=ERR)
    return out


for name, job in (("with an id", dict(subtask_id="7", task_id="7", subtask_name="Vase")), ("started at the printer", dict(subtask_id="0", task_id="0", subtask_name="Vase"))):
    for restart in (False, True):
        got = after(restart, **job)
        ok(f"{name}, {'restarted' if restart else 'running on'}", got == [1] * 10 + [2] * 4, got)
W.time = __import__("time")
done()
