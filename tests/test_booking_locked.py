"""The database is locked when a print ends: the next look books it, with its electricity."""
import sqlite3
from types import SimpleNamespace
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, report, spool, tray, unit, watcher
from filament_tool import db, energy, homeassistant, notices, stats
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



def after(name, module, what, state, skipped=0):
    """Locked once at this call, when the print is over: nothing of it is missing afterwards, and its message has its link."""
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
    for v, k in ((10.0, dict(gcode_state="PREPARE", mc_percent=0, **J(90))), (10.02, dict(gcode_state="RUNNING", mc_percent=60, s_obj=[1] * skipped))):
        val[0] = v
        report(p, **k)
        w.check()
    val[0], left, real = 10.04, [1], getattr(module, what)
    def once(*a, **k):
        if left[0]:
            left[0] = 0
            raise sqlite3.OperationalError("database is locked")
        return real(*a, **k)
    setattr(module, what, once)
    report(p, gcode_state=state, mc_percent=100 if state == "FINISH" else 60)
    for _ in range(3):
        w.check()
    setattr(module, what, real)
    x = prints()
    with db.session() as c:
        said = [(r["title"], r["link"]) for r in c.execute("SELECT title,link FROM notices WHERE key LIKE 'finish:%' OR key LIKE 'failed:%' OR key LIKE 'skip:%'")]
    ok(name + ": booked once, with its electricity", len(x) == 1 and not left[0] and x[0]["kwh"] == 0.04 and x[0]["skipped"] == (skipped or None)
       and spool(s)["remain_pct"] == (80 if state == "FINISH" else 88), (x, spool(s)))
    link = f"print:{x[0]['id']}:" if state == "FAILED" or skipped else ""
    ok(name + ": one message, it leads to the print", len(said) == 1 and said[0][1].startswith(link) and ("leftovers" in said[0][0]) == (state == "FAILED"), said)


for state in ("FINISH", "FAILED"):
    after(f"{state}, locked at the electricity", energy, "book", state)
    after(f"{state}, locked at the message", notices, "add", state)
after("objects skipped", energy, "book", "FINISH", 2)
after("objects skipped, locked at the message", notices, "add", "FINISH", 2)

done()
