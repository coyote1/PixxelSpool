"""A spool deleted while it prints: a new spool gets its id and must not be charged with that print."""
from helper import begin, clear, done, new_spool, ok, printer, prints, spool, step, tray, unit, used, watcher
from filament_tool.api import backups, spools

begin()
SLOT = "AMS 1 · Slot 1"
AMS = dict(ams=unit(tray(0, "AA" * 16), {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1"))


def run(how: str, restart: bool = False, back: bool = False):
    """The spool goes at 60 %, then a new one comes; back: it is the same one, added again."""
    clear()
    p, w = printer(weights={SLOT: 200}), watcher()
    old = new_spool(remain_pct=100, tray_uid="AA" * 16, weighed=1)
    step(p, w, gcode_state="IDLE", **AMS)
    step(p, w, gcode_state="PREPARE", mc_percent=0, subtask_id=f"{how}{restart}{back}", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
    step(p, w, gcode_state="RUNNING", mc_percent=60)
    if how == "one":
        spools.delete_spool(old)
    elif how == "several":
        spools.spools_bulk({"ids": [old, 9999], "action": "delete"})
    else:
        backups.reset({"confirm": backups.scanning.RESET_WORD})
    if restart:
        w = watcher()
    new = new_spool(remain_pct=100, weighed=1, **({"tray_uid": "AA" * 16} if back else {}))
    step(p, w, gcode_state="RUNNING", mc_percent=80)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    return old, new, spool(new)["remain_pct"], [used(x) for x in prints()]


for how in ("one", "several", "reset"):
    for restart in (False, True):
        old, new, left, got = run(how, restart)
        ok(f"{how}{', restarted' if restart else ''}: the new spool has the old id, but is still full", old == new and left == 100, (old, new, left))
        ok("  the print is recorded once with its amount, without a spool", got == [[(None, 200.0)]], got)

old, new, left, got = run("one", back=True)
ok("added again, it is in that slot: only what came after counts for it", 90 <= left < 100 and len(got) == 1 and got[0][0][0] is None
   and got[0][-1][0] == new and abs(sum(g for _, g in got[0]) - 200) < .2, (left, got))

# the printer is gone for long and stands idle then: the message has no spool to open
clear()
p, w = printer(weights={SLOT: 200}), watcher()
old = new_spool(remain_pct=100, tray_uid="AA" * 16, weighed=1)
step(p, w, gcode_state="IDLE", **AMS)
step(p, w, gcode_state="RUNNING", mc_percent=60, subtask_id="gone", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
ok("before: the spool of the running print is known", w._used_by(p.pid) == {old}, w._used_by(p.pid))
spools.delete_spool(old)
ok("deleted: no spool", w._used_by(p.pid) == set(), w._used_by(p.pid))
done()
