"""PixxelSpool stops while it sends a planned print, or one entry is broken: nothing is printed twice, nothing is forgotten in silence."""
from helper import done, ok
from plans import at, control, db, fresh, go, machine, notes, plan, planned, printfiles, printqueue, queue, row, why


def again():  # PixxelSpool starts anew: what is only in memory is gone
    control.start_pending.clear()
    control.sent_entry.clear()
    planned._sent.clear()
    planned._seen.clear()
    printfiles.reprinting.clear()
    planned.resume()


def crash():
    fresh()
    t = machine()
    q = plan()
    o = planned._start
    planned._start = lambda e: None
    go()
    planned._start = o
    ok("its time is used up", row(q)["start_at"] is None and not why())
    again()
    ok("crashed before sending: said", why() == planned.MISSED and row(q), (why(), row(q)))
    n = len(notes())
    again()
    go()
    ok("once, and no start", len(notes()) == n and not t.sent)
    fresh()
    t = machine()
    q = plan()
    go()
    ok("sent", len(t.sent) == 1)
    t.fresh = False
    again()
    planned.tick()
    ok("restarted after sending: undecided", row(q) is None and not why() and control.starting("p2"))
    t.fresh = True
    t.raw["print"].update(gcode_state="RUNNING", task_id="101", subtask_id="101")
    planned.tick()
    ok("it prints: nothing to say", row(q) is None and not why())
    with db.session() as c:
        ok("nothing left behind", not printqueue.tries(c))
    fresh()
    t = machine()
    q = plan()
    go()
    again()
    control.start_pending["p2"]["at"] -= 100
    planned.tick()
    ok("it never began: copy back and said", row(q) and why() == "The printer did not begin to print", (row(q), why()))
    fresh()
    t = machine()
    q = plan()
    t.start_print = lambda *a: {"ok": False, "reason": "no"}
    go()
    n = len(notes())
    again()
    ok("refused: nothing more after a restart", len(notes()) == n)


def broken():
    fresh()
    t2, t3 = machine("p2"), machine("p3")
    q1 = plan("p2")
    plan("p3")
    at(q1, -5)
    w = planned._why
    def bw(e):
        if e["printer"] == "p2":
            raise RuntimeError("broken")
        return w(e)
    planned._why = bw
    try:
        go()
    except RuntimeError:
        pass
    ok("one broken entry: the other starts", len(t3.sent) == 1 and not t2.sent)
    at(q1, -700)
    try:
        go()
    except RuntimeError:
        pass
    ok("and it says so in the end", row(q1)["start_at"] is None and "went wrong" in why(), why())
    planned._why = w
    fresh()
    t2, t3 = machine("p2"), machine("p3")
    q1 = plan("p2")
    plan("p3")
    at(q1, -5)
    l = planned._look
    def bl(pid, *a):
        if pid == "p2":
            raise RuntimeError("broken")
        return l(pid, *a)
    planned._look = bl
    try:
        go()
    except RuntimeError:
        pass
    ok("plate not known: only that printer waits", len(t3.sent) == 1 and not t2.sent and row(q1)["start_at"])
    planned._look = l
    go()
    ok("then it starts", len(t2.sent) == 1)
    fresh()
    machine()
    q = plan(now=False)
    with db.session(write=True) as c:
        c.execute("UPDATE queue SET dry_st='{broken' WHERE id=?", (q,))
    ok("damaged entry: the queue still opens", len(queue.view()["entries"]) == 1)


for f in (crash, broken):
    f()

done()
