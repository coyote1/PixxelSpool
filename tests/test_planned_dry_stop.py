"""Drying before a planned print: how hot, and it stops when the print is taken back, but not when somebody else needs it."""
import time
from helper import done, ok
from plans import Printer, add, at, fresh, go, machine, plan, planned, printqueue, queue, wait
from filament_tool import db


def entry(q):

    return next(e for e in printqueue.rows(db.connect()) if e["id"] == q)


def temps():
    fresh()
    with db.session(write=True) as c:
        pid = c.execute("SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name LIKE 'PETG%' LIMIT 1").fetchone()[0]
        c.execute("INSERT INTO spools (product_id,status,ams_slot,printer_id,ams_bound) VALUES (?,'in_use','AMS 1 · Slot 1','p2',1)",
                  (pid,))
        sid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
    machine()
    q = add()
    u = planned.dry_units(entry(q), "p2")[0]
    ok("PETG booked, the printer says PLA: 45 °C", u and u[0]["temp"] == 45 and u[0]["filament"] == "PLA", u)
    with db.session(write=True) as c:
        c.execute("DELETE FROM spools WHERE id=?", (sid,))
    u = planned.dry_units(entry(q), "p2")[0]
    ok("PLA alone", u[0]["temp"] == 45)


class Dryer(Printer):
    def control(s, act, a):
        s.cmd.append((act, dict(a)))
        u = s.raw["print"]["ams"]["ams"][0]
        if act == "dry":
            u.update(dry_time=a["hours"] * 60, dry_setting={"dry_temperature": a["temp"], "dry_filament": a["filament"]})
        if act == "dry_stop":
            u["dry_time"] = 0
        return {"ok": True, "reason": ""}


def drying(on=None):
    fresh()
    t = machine(kind=Dryer)
    q = plan(now=False, start_at=time.time() + 5 * 3600, dry=4)
    at(q, 4 * 3600 + 500)
    if on:
        t.raw["print"]["ams"]["ams"][0].update(dry_time=on, dry_setting={"dry_temperature": 45, "dry_filament": "PLA"})
    go()
    return t, q


def stops():
    t, q = drying()
    ok("dries", [c[0] for c in t.cmd] == ["dry"], t.cmd)
    queue.queue_remove(q)
    wait()
    ok("entry removed: stopped", [c[0] for c in t.cmd] == ["dry", "dry_stop"], t.cmd)
    t, q = drying()
    queue.queue_change(q, {"start_at": None})
    wait()
    ok("time removed: stopped", [c[0] for c in t.cmd] == ["dry", "dry_stop"], t.cmd)
    t, q = drying()
    queue.queue_change(q, {"printer": None})
    wait()
    ok("other printer: stopped", [c[0] for c in t.cmd] == ["dry", "dry_stop"], t.cmd)
    t, q = drying()
    queue.queue_change(q, {"start_at": time.time() + 6 * 3600, "on": "p2", "clear": True, "dry": 4})
    wait()
    ok("only another time: goes on", [c[0] for c in t.cmd] == ["dry"], t.cmd)
    t, q = drying(100)
    queue.queue_remove(q)
    wait()
    ok("dried before already: goes on", not t.cmd, t.cmd)
    t, q = drying()
    t.raw["print"]["ams"]["ams"][0].update(dry_time=600)
    queue.queue_remove(q)
    wait()
    ok("set anew by hand: goes on", [c[0] for c in t.cmd] == ["dry"], t.cmd)
    t, q = drying()
    t.raw["print"]["ams"]["ams"][0]["dry_setting"]["dry_temperature"] = 55
    queue.queue_remove(q)
    wait()
    ok("hotter by hand: goes on", [c[0] for c in t.cmd] == ["dry"], t.cmd)
    t, q = drying()
    q2 = plan(now=False, start_at=time.time() + 5 * 3600, dry=4)
    at(q2, 4 * 3600 + 500)
    go()
    queue.queue_remove(q)
    wait()
    ok("another planned print uses it: goes on", [c[0] for c in t.cmd] == ["dry"], t.cmd)
    fresh()
    t = machine(kind=Dryer)
    q = plan(now=False, start_at=time.time() + 5 * 3600, dry=4)
    at(q, 4 * 3600 + 500)
    o = Dryer.control
    def ctl(act, a):
        r = o(t, act, a)
        if act == "dry":
            queue.queue_remove(q)
        return r
    t.control = ctl
    go()
    ok("removed while the command goes out: stopped", [c[0] for c in t.cmd] == ["dry", "dry_stop"], t.cmd)


for f in (temps, stops):
    f()

done()
