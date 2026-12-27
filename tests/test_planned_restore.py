"""A backup is restored while a print is planned: no print starts because of a backup, and the bell says that this one does not."""
from helper import done, ok, refused
from plans import add, at, db, fresh, go, machine, notes, plan, queue, row
from filament_tool.api import backups


def missed() -> list:
    return [a for t, a in notes() if t.startswith("Planned print not started")]


for name in ("in the backup, too", "planned after the backup"):
    fresh()
    p = machine()
    if name.startswith("in"):
        q = plan(now=False)
        blob = db.backup("test", series=False).read_bytes()
    else:
        blob = db.backup("test", series=False).read_bytes()
        q = plan(now=False)
    add()       # one without a time has nothing to miss
    backups._restore({"inventory.db": blob})
    ok(f"{name}: said once", missed() == [["Flowerpot", "Backup restored"]], notes())
    go()
    ok(f"{name}: not printed", not p.sent and not any(r["start_at"] for r in queue.view()["entries"]), p.sent)
fresh()
machine()
at(plan(now=False), -7200)      # its time went by just now or while PixxelSpool was off: nobody has said it yet either
backups._restore({"inventory.db": blob})
ok("one whose time has come", len(missed()) == 1, notes())
fresh()
machine()
q = plan(now=False)
ok("a backup that is turned down changes nothing", refused(backups._restore, {"inventory.db": b"x" * 5000}) and row(q)["start_at"] and not missed(), notes())
done()
