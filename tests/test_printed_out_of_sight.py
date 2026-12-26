"""A copy of the queue is printed while the printer cannot be reached, start to end. Another print fails there later before its first
layer: the copy that was printed does not wait again for that. One that failed itself still does."""
from helper import done, ok
from plans import add, by_hand, control, fresh, machine, planned, row


def unseen(**after):
    fresh()
    t, q = machine(), add(2)
    by_hand(q)
    t.fresh = False
    planned.tick()
    t.raw["print"].update(after)
    t.fresh = True
    planned.tick()
    if "p2" in control.start_pending:
        control.start_pending["p2"]["at"] -= 100
    planned.tick()
    ok("decided", not control.start_pending and row(q)["done"] == 1, row(q))
    control.queue_tried("p2", False)        # the watcher: a print on this printer failed before its first layer
    return row(q)["done"]


NEW = dict(task_id="0", subtask_id="0", subtask_name="x")
ok("printed: another one that fails changes nothing", unseen(gcode_state="FINISH", **NEW) == 1)
ok("just preparing, then it fails: waits again", unseen(gcode_state="PREPARE", **NEW) == 0)
ok("it had failed itself: waits again", unseen(gcode_state="FAILED", **NEW) == 0)
done()
