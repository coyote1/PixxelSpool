"""The database is locked at the message of a print that ends right before midnight: the look after midnight does not book it again."""
import datetime
import sqlite3
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, report, spool, tray, unit, watcher
from filament_tool import notices, watcher as watching

begin(update_check=False)
E4 = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
S = "AMS 1 · Slot 1"
day = [datetime.date(2026, 12, 31)]


class Day(datetime.date):
    @classmethod
    def today(cls):
        return day[0]


watching.date = Day
real = notices.add


def go(name, job, state, left):
    clear()
    day[0] = datetime.date(2026, 12, 31)
    p, w = printer("p1"), watcher()
    s = new_spool(remain_pct=100)
    p.file_weights = {S: 200}
    report(p, gcode_state="IDLE", ams=unit(tray(0), *E4, bits="1"))
    w.check()
    put_in(S, s)
    J = dict(subtask_id=job, subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
    report(p, gcode_state="PREPARE", mc_percent=0, **J)
    w.check()
    report(p, gcode_state="RUNNING", mc_percent=50)
    w.check()
    tries = [1]

    def add(kind, key, *a, **k):
        if tries[0] and key.split(":")[0] in ("finish", "failed"):
            tries[0] = 0
            raise sqlite3.OperationalError("database is locked")
        return real(kind, key, *a, **k)
    notices.add = add
    report(p, gcode_state=state, mc_percent=100 if state == "FINISH" else 50)
    w.check()
    day[0] = datetime.date(2027, 1, 1)
    w.check()
    w.check()
    notices.add = real
    ok(name + ": booked once", not tries[0] and len(prints()) == 1 and spool(s)["remain_pct"] == left, (prints(), spool(s)))
    # the same job id again on the new day is another print
    report(p, gcode_state="PREPARE", mc_percent=0, **J)
    w.check()
    report(p, gcode_state="RUNNING", mc_percent=50)
    w.check()
    report(p, gcode_state="FINISH", mc_percent=100)
    w.check()
    ok(name + ": printed again, booked again", len(prints()) == 2 and spool(s)["remain_pct"] == left - 20, (prints(), spool(s)))


go("finished", "77", "FINISH", 80)
go("failed", "78", "FAILED", 90)
go("started on the printer", "0", "FINISH", 80)

done()
