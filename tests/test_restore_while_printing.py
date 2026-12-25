"""A backup restored while a printer prints: the print is booked on the spools of the backup, and nothing old is booked again."""
import tempfile
from pathlib import Path
from helper import begin, clear, done, new_spool, ok, printer, prints, spool, step, tray, unit, used, watcher
from filament_tool import db
from filament_tool.api import backups

begin()
EMPTY = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
SLOT = "AMS 1 · Slot 1"
RED, BLUE = "AA" * 16, "BB" * 16
JOB = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
AMS = dict(ams=unit(tray(0, RED), *EMPTY, bits="1"))

# the backup: number 1 is a blue spool in the storage, the red one has number 2
clear()
blue, red = new_spool(remain_pct=100, tray_uid=BLUE, weighed=1), new_spool(remain_pct=100, tray_uid=RED, weighed=1)
name = Path(tempfile.mkdtemp()) / "x.db"
db.copy_to(name)
backup = {"inventory.db": name.read_bytes()}

for when in ("in the middle", "in the middle, between two looks"):
    clear()
    p, w = printer(weights={SLOT: 200}), watcher()
    here = new_spool(remain_pct=100, tray_uid=RED, weighed=1)
    step(p, w, gcode_state="IDLE", **AMS)
    step(p, w, gcode_state="PREPARE", mc_percent=0, **JOB)
    step(p, w, gcode_state="RUNNING", mc_percent=60)
    backups._restore(dict(backup))
    ok(when + ": nothing is known from before", not w._seats and not w._runs and w.restored)
    if when.endswith("looks"):
        w._seats["p1"] = {SLOT: [{"spool_id": here}]}       # a look that ran meanwhile
    step(p, w, gcode_state="RUNNING", mc_percent=61, **AMS)
    step(p, w, gcode_state="RUNNING", mc_percent=80)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    x = prints()
    ok(when + ": booked once, all on the red one", len(x) == 1 and [i for i, *_ in used(x[0])] == [red], x)
    ok(when + ": the blue one is not touched", spool(blue)["remain_pct"] == 100, spool(blue))

# a print that was over before: not booked again
clear()
p, w = printer(weights={SLOT: 200}), watcher()
here = new_spool(remain_pct=100, tray_uid=RED, weighed=1)
step(p, w, gcode_state="IDLE", **AMS)
step(p, w, gcode_state="RUNNING", mc_percent=50, **JOB)
step(p, w, gcode_state="FINISH", mc_percent=100)
backups._restore(dict(backup))
step(p, w, gcode_state="FINISH", mc_percent=100, **AMS)
ok("over before the restore: not booked into the backup", not prints(), prints())
done()
