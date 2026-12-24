"""The database is locked when a print ends: the next look books it, with its electricity."""
import sqlite3
from types import SimpleNamespace
from helper import begin, clear, done, new_spool, ok, printer, put_in, report, spool, tray, unit, watcher
from filament_tool import db, homeassistant, stats
from filament_tool.api import control

HA = lambda: SimpleNamespace(state={"energy": {"p1": val[0]}})
begin(meters={"p1": "sensor.x"}, update_check=False, kwh_price=0.3)
E4 = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
S = "AMS 1 · Slot 1"
J = lambda i: dict(subtask_id=str(i), subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
val = [10.0]
homeassistant.read_energy = lambda e, timeout=5: val[0]
control.queue_tried = lambda *a: None
real = stats.record_print


def go(name, locked, unseen=False, again=False):
    clear()
    with db.session() as c:
        c.execute("DELETE FROM energy")
    p, w = printer("p1"), watcher()
    w.get_ha = HA
    s = new_spool(remain_pct=100)
    p.file_weights = {S: 200}
    val[0] = 10.0
    report(p, gcode_state="IDLE", ams=unit(tray(0), *E4, bits="1"))
    w.check()
    put_in(S, s)
    report(p, gcode_state="PREPARE", mc_percent=0, **J(77))
    w.check()
    val[0] = 10.02
    report(p, gcode_state="RUNNING", mc_percent=60)
    w.check()
    val[0] = 10.04
    left = [locked]
    def rec(*a, **k):
        if left[0]:
            left[0] -= 1
            raise sqlite3.OperationalError("database is locked")
        return real(*a, **k)
    stats.record_print = rec
    if unseen:  # the next print runs already at the next look
        report(p, mc_percent=99)
        w.check()
        report(p, gcode_state="FINISH", mc_percent=100)
        report(p, gcode_state="PREPARE", mc_percent=0, **J(78))
    else:
        report(p, gcode_state="FINISH", mc_percent=100)
    for _ in range(locked + 2):
        w.check()
    want = [0.04]
    if again:  # a second print: with its own
        for v, k in ((10.04, dict(gcode_state="PREPARE", mc_percent=0, **J(79))),
                     (10.07, dict(gcode_state="RUNNING", mc_percent=50)), (10.07, dict(gcode_state="FINISH", mc_percent=100))):
            val[0] = v
            report(p, **k)
            w.check()
        want = [0.04, 0.03]
    with db.session() as c:
        got = [r[0] for r in c.execute("SELECT kwh FROM prints ORDER BY id")]
    ok(name, got == want and spool(s)["remain_pct"] == 100 - 20 * len(want), (got, spool(s)["remain_pct"]))
    stats.record_print = real


go("booked at once", 0)
go("locked once", 1)
go("locked twice", 2)
go("locked once, then another print", 1, again=True)
go("the next print runs already", 0, unseen=True)
go("the next print runs already, locked once", 1, unseen=True)

done()
