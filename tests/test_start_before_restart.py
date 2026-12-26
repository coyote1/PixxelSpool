"""PixxelSpool stops right after a print was started by hand, before its printer takes it up: no second start (a planned print is due
just then), and the copy waits again when the printer never begins."""
import sqlite3
from helper import done, ok, refused
from plans import add, at, by_hand, control, db, fresh, go, machine, plan, planned, printfiles, printqueue, queue, row, why


def again():  # PixxelSpool starts anew: what is only in memory is gone
    for x in (control.start_pending, control.sent_entry, planned._sent, planned._seen, printfiles.reprinting, printfiles.sending_q):
        x.clear()
    planned.resume()


def tries():
    with db.session() as c:
        return printqueue.tries(c)


def late():
    control.start_pending["p2"]["at"] -= 100
    planned.tick()


def started(copies=2):
    fresh()
    t, q, p = machine(), add(copies), plan(now=False)
    by_hand(q)
    ok("sent by hand", len(t.sent) == 1 and (row(q) or {"done": 1})["done"] == 1)
    return t, q, p


t, q, p = started()
at(p, -1)
again()
go()
ok("a planned print is due: no second start", len(t.sent) == 1, len(t.sent))
ok("nor one by hand", refused(by_hand, q) and len(t.sent) == 1, len(t.sent))
t.raw["print"].update(gcode_state="PREPARE", task_id="101", subtask_id="101")
go()
ok("taken up: the copy stays counted, nothing left behind", row(q)["done"] == 1 and not control.start_pending and not tries(), (row(q), tries()))

t, q, p = started()
again()
late()
ok("never begun: the copy waits again, once", row(q)["done"] == 0 and not tries() and not control.sent_entry, row(q))
again()
ok("over: nothing after the next restart", not control.start_pending)

t, q, p = started(1)
queue.queue_remove(q)
again()
late()
ok("removed meanwhile: it does not come back", row(q) is None, row(q))

fresh()
t, q = machine(), add()
t.start_print = lambda *a: {"ok": False, "reason": "no"}
refused(by_hand, q)
again()
ok("refused: nothing to wait for", not control.start_pending and not tries() and row(q)["done"] == 0, (control.start_pending, tries()))

fresh()
t = machine()
by_hand(None)
again()
ok("without the queue: waited for, too", control.starting("p2"))
late()
ok("... and then over", not control.starting("p2") and not tries() and not why())

fresh()
t, keep = machine(), printqueue.set_try


def full(*a):
    raise sqlite3.OperationalError("database or disk is full")


printqueue.set_try = full
by_hand(None)
late()
printqueue.set_try = keep
ok("cannot be noted: printed all the same", len(t.sent) == 1 and not control.start_pending, len(t.sent))

done()
