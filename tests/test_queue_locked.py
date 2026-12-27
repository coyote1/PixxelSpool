"""The database is locked when a print from the queue fails before its first layer: its copy waits again at the next look, once."""
import sqlite3
from helper import begin, clear, done, notes, ok, print_file, printer, prints, report, tray, unit, watcher
from filament_tool import archive, db, printqueue
from filament_tool.api import control

begin(archive=True, update_check=False)
sha = archive.keep(print_file().getvalue(), "Flowerpot.gcode.3mf")
E4 = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
real = printqueue.back


def go(name, end, copies=1, locked=1):
    clear()
    with db.session(write=True) as c:
        printqueue.ensure(c)
        c.execute("DELETE FROM queue")
        q = printqueue.add(c, sha, 1, None, copies)
    p, w = printer("p1"), watcher()
    report(p, gcode_state="IDLE", ams=unit(tray(0), *E4, bits="1"))
    w.check()
    with db.session(write=True) as c:
        control.sent_entry["p1"] = printqueue.started(c, q, sha, 1, "p1")
    left = [locked]

    def back(*a):
        if left[0]:
            left[0] -= 1
            raise sqlite3.OperationalError("database is locked")
        return real(*a)
    printqueue.back = back
    report(p, gcode_state="PREPARE", mc_percent=0, mapping=[0], subtask_id=name, subtask_name="Flowerpot", gcode_file="x.3mf", plate_idx=1)
    w.check()
    report(p, gcode_state=end, mc_percent=0)
    for _ in range(locked + 3):
        w.check()
    printqueue.back = real
    with db.session() as c:
        got = [(r["copies"], r["done"]) for r in c.execute("SELECT copies, done FROM queue")]
    ok(f"{name}: the copy waits again", got == [(copies, 0)] and not left[0] and not control.sent_entry, (got, control.sent_entry))
    if end == "FAILED":
        ok(f"{name}: booked and told once", len(prints()) == 1 and sum("failed" in t or "not finished" in t for t, _ in notes()) == 1, (prints(), notes()))


go("not locked", "FAILED", locked=0)
go("failed", "FAILED")
go("failed, one of two copies", "FAILED", 2)
go("failed, locked twice", "FAILED", locked=2)
go("cancelled, the printer says idle", "IDLE")

done()
