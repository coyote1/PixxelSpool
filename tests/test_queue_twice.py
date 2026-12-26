"""The window of a waiting print is open on two devices: each copy is printed once, whoever is first and on whichever printer."""
import threading

from plans import FILE, add, archive, fresh, live, machine, printerfiles, printfiles, row
from helper import done, ok
from filament_tool import db, logic

SLOTS = {str(f["id"]): 0 for f in archive.meta(FILE)["plates"][0]["filaments"]}


def start(pid: str, q) -> str:
    try:
        printfiles.archive_print(FILE, {"printer": pid, "plate": 1, "slots": SLOTS, "queue": q})
        return ""
    except logic.InventoryError as e:
        return str(e)


def rig(copies: int) -> int:
    fresh()
    machine("p2")
    machine("p3")
    return add(copies)


def sent() -> list:
    return [len(live.printers[p].sent) for p in ("p2", "p3")]


def together(q) -> list:
    """Both files are on their way at the same time."""
    meet = threading.Barrier(2, timeout=10)
    def up(*a, **k):
        meet.wait()
        return "/x.gcode.3mf"
    printerfiles.upload_print_file = up
    got = []
    ts = [threading.Thread(target=lambda p=p: got.append(start(p, q))) for p in ("p2", "p3")]
    for t in ts:
        t.start()
    for t in ts:
        t.join(20)
    return sorted(got)


GONE = "No longer in the queue"
q = rig(1)
ok("the first device prints it", start("p2", q) == "" and row(q) is None)
ok("the second one does not print it again", start("p3", q) == GONE and sent() == [1, 0], sent())
ok("and nothing is left locked", not printfiles.reprinting and not printfiles.sending_q)
ok("without the queue it can be printed again", start("p3", None) == "" and sent() == [1, 1], sent())

q = rig(2)
ok("two copies: one on each", [start("p2", q), start("p3", q)] == ["", ""] and sent() == [1, 1] and row(q) is None, sent())
q = rig(2)
ok("both at the same time", together(q) == ["", ""] and sent() == [1, 1] and row(q) is None, sent())
q = rig(1)
ok("one copy, both at the same time: one prints", together(q) == ["", GONE] and sum(sent()) == 1 and row(q) is None, sent())

q = rig(1)
def away(*a, **k):
    raise OSError("away")
printerfiles.upload_print_file = away
ok("the file did not get there: the copy still waits", start("p2", q) and row(q)["done"] == 0 and sent() == [0, 0])
printerfiles.upload_print_file = lambda *a, **k: "/x.gcode.3mf"
live.printers["p2"].start_print = lambda *a: {"ok": False, "reason": "no"}
try:
    start("p2", q)
except Exception:
    pass
ok("the printer refused it: the same", row(q)["done"] == 0)
ok("and it can be started", start("p3", q) == "" and sent()[1] == 1 and row(q) is None)

q = rig(1)
with db.session(write=True) as c:
    c.execute("UPDATE queue SET plate = 2 WHERE id = ?", (q,))
ok("another plate chosen in its window: printed, not counted", start("p2", q) == "" and row(q)["done"] == 0)
done()
