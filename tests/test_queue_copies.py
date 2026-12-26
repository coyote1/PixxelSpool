"""Several copies in the print queue, for whichever printer is free: the second one is the next print of the second printer. The button
there starts it, Home Assistant and the notice after a print name it. Never more than there are, never with the wrong filament."""
import threading
from helper import done, ok, refused, tray
from filament_tool import printqueue
from filament_tool.api import queue
from plans import add, fresh, machine, row


def two(copies: int, second=None, **k) -> tuple:
    fresh()
    a = machine("p1")
    b = machine("p2", {"ams": [{"id": "0", "info": "1003", "tray": [second]}], "tray_exist_bits": "1", "ams_exist_bits": "1"} if second else None, **k)
    return a, b, add(copies)


def at(pid: str) -> dict:
    return next(p for p in queue.view()["printers"] if p["id"] == pid)


entry = lambda: queue.view()["entries"][0]
sent = lambda *t: [len(x.sent) for x in t]

a, b, q = two(2)
ok("next on both", [(at(p)["next"], at(p)["ready"]) for p in ("p1", "p2")] == [(q, True)] * 2, queue.view()["printers"])
ok("the entry names one of them, as before", entry()["ready"] == entry()["printer_now"] == "p1", entry())
ok("the notice after a print names it", (queue.queue_next("p2") or [""])[0].startswith("Flowerpot"), queue.queue_next("p2"))
queue.start_next("p2")
ok("the button at the second printer starts it there", sent(a, b) == [0, 1] and row(q)["done"] == 1, (sent(a, b), row(q)))
ok("the other copy waits for the first one", (at("p1")["next"], at("p1")["ready"], at("p2")["ready"]) == (q, True, False), queue.view()["printers"])
ok("pressed again: not a second one", refused(queue.start_next, "p2") and sent(a, b) == [0, 1])
queue.start_next("p1")
ok("the last copy", sent(a, b) == [1, 1] and row(q) is None)

a, b, q = two(2)
queue.start_next("p1")
ok("the first printer was started and has not said how long it takes: the other copy is for the second one", at("p2")["next"] == q and at("p2")["ready"], queue.view()["printers"])
queue.control.start_pending.clear()
a.raw["print"].update(gcode_state="PREPARE", mc_remaining_time=0, mc_percent=0, task_id="200", subtask_id="200")
ok("... also while it prepares", at("p2")["next"] == q and at("p2")["ready"], queue.view()["printers"])
queue.start_next("p2")
ok("... and starts there", sent(a, b) == [1, 1] and row(q) is None, sent(a, b))

a, b, q = two(2)
go = [threading.Thread(target=queue.start_next, args=(p,)) for p in ("p1", "p2")]
[t.start() for t in go], [t.join(20) for t in go]
ok("both buttons at once: one each", sent(a, b) == [1, 1] and row(q) is None, sent(a, b))

a, b, q = two(1)
ok("one copy: only for one printer", at("p2")["next"] is None and not at("p2")["ready"] and refused(queue.start_next, "p2") and sent(a, b) == [0, 0])

for what, other in (("color", tray("0", color="FF0000FF")), ("material", tray("0", material="PETG", color="00AE42FF"))):
    a, b, q = two(2, other)
    ok(f"another {what} in the second printer: not ready", at("p1")["ready"] and at("p2")["next"] == q and not at("p2")["ready"], queue.view()["printers"])
    try:
        queue.start_next("p2")
        said = ""
    except queue.logic.InventoryError as e:
        said = str(e)
    ok("the button says why and starts nothing", said in queue.HOLD and sent(a, b) == [0, 0] and row(q)["done"] == 0, said)

a, b, q = two(2, gcode_state="RUNNING", mc_remaining_time=30)
ok("still printing: named, not ready", at("p2")["next"] == q and not at("p2")["ready"] and refused(queue.start_next, "p2") and sent(a, b) == [0, 0], at("p2"))
a, b, q = two(2)
b.fresh = False
ok("its state is not known: not ready", not at("p2")["ready"] and refused(queue.start_next, "p2") and sent(a, b) == [0, 0], at("p2"))

P = [{"id": p, "model": "A1", "online": True, "state": "FINISH"} for p in ("p1", "p2")]
m = {"model": "A1", "plates": [{"plate": 1, "minutes": 60}]}
e = lambda i, n: {"id": i, "plate": 1, "printer": None, "copies": n, "done": 0, "meta": m}
r = printqueue.plan([e(1, 2), e(2, 1)], P)
ok("a later entry does not step in front of the second copy", [r["printers"][p]["next"] for p in ("p1", "p2")] == [1, 1] and "ready" not in r["entries"][2], r)
done()
