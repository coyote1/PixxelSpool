"""A print ended: it is booked by the background thread, after the pages heard that the printer is done. They have to hear it once
more when it is booked, or "Today" and what is left on the spools stay as before the print until something else changes."""
import time
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, spool, step, tray, unit

begin()
from filament_tool import live, watcher
from filament_tool.api import ams

EMPTY = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
SLOT = "AMS 1 · Slot 1"
told = []       # (prints booked, what is left) at the moment the pages are told


def run(weights, end="FINISH", percent=100):
    clear()
    p = printer(weights=weights)
    w = live.watch = watcher.Watcher(lambda: dict(live.printers), lambda i: "", lambda: None, lambda i: ams.job_view(i), lambda: None,
                                     lambda: told.append((len(prints()), spool(s)["remain_pct"])))
    s = new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", mc_percent=0, ams=unit(tray(0), *EMPTY, bits="1"))
    put_in(SLOT, s)
    step(p, w, gcode_state="PREPARE", mc_percent=0, subtask_id="77", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
    step(p, w, gcode_state="RUNNING", mc_percent=50)
    told.clear()
    step(p, w, gcode_state=end, mc_percent=percent)
    return p, w, s


run({SLOT: 200})
ok("finished: told once it is booked", told == [(1, 80)], told)
run({SLOT: 200}, "FAILED", 50)
ok("cancelled: the same", told and told[-1] == (1, 90), told)

p, w, s = run({})       # the file could not be read yet
ok("without its file", told and told[-1] == (1, 100), told)
watcher.LATE_WAITS, p.file_weights = (0,), {SLOT: 200}
p.read_late = lambda task: p.state.update(weights={SLOT: 200}, weights_task=task) or True
told.clear()
key = prints()[0]["task"]
w._late("t1", key.split("|")[0], key, "x", 100, {SLOT: [{"at": 0, "spool_id": s}]}, [[time.monotonic(), 100]])
ok("its amounts came later: told again", told == [(1, 80)], (told, prints()))
done()
