"""The next copy of a file fails while the printer cannot be reached: PixxelSpool only sees "finished" (the copy before) and then
"failed". Before its first layer the copy waits again, what the copy before reached does not count for it."""
from helper import begin, clear, done, notes, ok, print_file, printer, prints, report, tray, unit, watcher
from filament_tool import archive, db, printqueue
from filament_tool.api import control

begin(archive=True, update_check=False)
sha = archive.keep(print_file().getvalue(), "Flowerpot.gcode.3mf")
AMS = unit(tray(0), {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1")
POT = dict(subtask_id="0", task_id="0", subtask_name="Flowerpot", gcode_file="Flowerpot.3mf", mapping=[0], ams=AMS)


def queue() -> list:
    with db.session() as c:
        return [(r["copies"], r["done"]) for r in c.execute("SELECT copies, done FROM queue")]


def send(q) -> None:
    with db.session(write=True) as c:
        control.sent_entry["p1"] = printqueue.started(c, q, sha, 1, "p1")


for name, percent, left in (("before the first layer", 0, 1), ("half way", 50, 2)):
    clear()
    with db.session(write=True) as c:
        printqueue.ensure(c)
        c.execute("DELETE FROM queue")
        q = printqueue.add(c, sha, 1, None, 3)
    p, w = printer("p1"), watcher()
    for st, x in (("IDLE", 0), ("PREPARE", 0), ("RUNNING", 60), ("FINISH", 100)):
        if st == "PREPARE":
            send(q)
        report(p, gcode_state=st, mc_percent=x, **(POT if st != "IDLE" else {"ams": AMS}))
        w.check()
    ok("the first copy is printed", queue() == [(3, 1)] and len(prints()) == 1, (queue(), prints()))
    send(q)
    p.fresh = False         # out of reach right after the start
    w.check()
    report(p, gcode_state="FAILED", mc_percent=percent, **POT)
    p.fresh = True
    w.check()
    w.check()
    ok(f"failed {name}, unseen: the queue", queue() == [(3, left)] and not control.sent_entry, (queue(), control.sent_entry))
    ok("... told", sum("failed" in t for t, _ in notes()) == 1, notes())
done()
