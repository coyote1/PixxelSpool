"""Planned prints: what is wrong with the filament is found long before the time, told once with a push while there is time to do
something, and the print does not start without a person when it is not enough or a replacement color is not loaded."""
import time
from helper import NO_CHIP, Clock, Queue, done, new_spool, ok, refused, tray
from filament_tool import bambu, db, notices, planned, planned_check, printqueue, push
from filament_tool.api import queue

rig = Queue()
entry, due, look = rig.entry, rig.due, rig.look
clock = Clock(running=True)
planned.time = printqueue.time = planned_check.time = clock
at_hour = lambda h, day=0: planned_check._clock(time.time(), h, day)
pushes = []
push.notify = lambda kind, title, args, *a, **k: pushes.append((kind, title, args))
FILE = [{"id": 1, "type": "PLA", "color": "#00AE42", "grams": 42}]
NEAR = "Not enough filament for the planned print"
with db.session() as c:
    GREEN, RED = (c.execute("SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name='PLA Basic' AND p.hex LIKE ?", (h,)).fetchone()[0]
                  for h in ("#00AE42%", "#C12E1F%"))


def slots(*trays):
    rig.ams["tray"][:] = trays
    rig.report["ams"]["tray_exist_bits"] = "f"
    rig.online()


def green(i=0, remain=100, **k):
    """With a chip: only then the AMS measures how much is left."""
    return tray(i, f"{i + 1:032X}", color="00AE42FF", remain=remain, **k)


def fresh(hour=12, ahead=24, remain=100, **k):
    """Now it is this hour, a print is planned for so many hours later."""
    clock.off = 0
    clock.off = at_hour(hour, 1) - time.time()
    rig.reset()
    slots(green(remain=remain))
    pushes.clear()
    for x in (planned_check._since, planned_check._gone):
        x.clear()
    planned_check._last.update(sig=None, at=0)
    return rig.plan(ahead=ahead * 3600, **k)


def go(hours, step=300):
    """Time goes by, in steps of a few minutes."""
    for _ in range(max(1, round(hours * 3600 / step))):
        clock.go(step)
        look()


bell = lambda: [n["title"] for n in notices.listing()["items"] if n["key"].startswith("plancheck:")]
code = lambda q: (entry(q).get("problem") or {}).get("code")

# enough or not
q = fresh()
go(2)
ok("all is well: nothing to say", not entry(q).get("problem") and not pushes and not bell(), (entry(q), pushes))
q = fresh(remain=1)
e = entry(q)
ok("the window says it at once", e["problem"] == {"code": "short", "low": [{"id": 1, "need": 42, "have": 10, "product": None, "label": e["problem"]["low"][0]["label"]}]}, e)
ok("and the planning window, before it is planned", queue.queue_drying(rig.add(), "p2", clock.time() + 600)["problem"]["code"] == "short")
go(22)
ok("shown already: no push for a long time", not pushes and not bell(), pushes)
go(1.5)
ok("an hour before, once", len(pushes) == 1 and pushes[0][0] == "job" and pushes[0][1].startswith(NEAR) and pushes[0][2][0] == rig.NAME and pushes[0][2][2:] == [42, 10], pushes)
q = fresh(remain=1, ahead=.6)
go(.5)
ok("planned at short notice: the window was enough", not pushes, pushes)
q = fresh()
slots(green(remain=1))
look()
ok("a spool being changed calls nobody", not pushes and code(q) == "short")
go(.3)
ok("too little later on: told right away", len(pushes) == 1 and bell(), pushes)
go(23)
ok("once", len(pushes) == 1, pushes)
q = fresh()
slots(green(remain=1))
go(.3)
slots(green())
look()
ok("put right: the notice goes by itself", not bell() and not entry(q).get("problem"), bell())
go(1.2)
slots(green(remain=1))
go(.3)
ok("again too little, much later: told again", len(pushes) == 2 and bell(), pushes)
rig.change(q, start_at=None)
look()
ok("no time any more: the notice goes", not bell())

# at night
q = fresh(hour=15, ahead=15, remain=1)      # starts at 6
go(5.8)
ok("not in the afternoon", not pushes)
go(.5)
ok("the evening before, not at 5 in the morning", len(pushes) == 1, (pushes, time.ctime(clock.time())))
q = fresh(hour=23, ahead=13)
slots(green(remain=1))
go(7)
ok("the night is quiet", not pushes and not bell(), pushes)
go(1.2)
ok("in the morning", len(pushes) == 1, pushes)
q = fresh(hour=23, ahead=3)
slots(green(remain=1))
go(1)
ok("it starts at night: only in the bell", not pushes and len(bell()) == 1, (pushes, bell()))

# at its time
q = fresh(remain=1)
due(q)
look()
e = entry(q)
ok("does not start", not rig.sent and rig.last() == ("Planned print not started: {0}. {1}", [rig.NAME, "Not enough filament"]), rig.last())
ok("stays with the reason, a person can start it", e["start_at"] is None and e["stuck"] and e["held"] == "p2" and not e.get("ready") and e["problem"]["code"] == "short", e)
ok("no button starts it", refused(queue.start_next, "p2"))
slots(green())
e = entry(q)
ok("put right: like any other one", not e.get("problem") and e["ready"] == "p2", e)
slots(green(remain=1))
rig.plan(q)
ok("planned anew", entry(q)["stuck"] is False and entry(q)["start_at"])
q = fresh(remain=2)
due(q)
look()
ok("the AMS measures roughly: tight is let through", len(rig.sent) == 1, rig.last())
q = fresh(remain=-1)
due(q)
look()
ok("nobody knows how much: starts", len(rig.sent) == 1, rig.last())

# what else uses it
q = fresh(remain=7)
q2, q3 = rig.plan(ahead=25 * 3600), rig.plan(ahead=26 * 3600)
ok("the third one finds too little", [code(x) for x in (q, q2, q3)] == [None, None, "short"], [entry(x).get("problem") for x in (q, q2, q3)])
rig.change(q, start_at=None)
ok("one less before it", code(q3) is None, entry(q3))
q = fresh(remain=7)
rig.report.update(gcode_state="RUNNING", mc_percent=50)
job = bambu.job(rig.printer.raw)
rig.printer.state.update(job=job, weights={"AMS 1 · Slot 1": 60}, weights_task=job["task"], weights_fils={})
ok("what prints now takes 30 g more: enough", code(q) is None, entry(q))
rig.printer.state["weights"] = {"AMS 1 · Slot 1": 160}
ok("80 g more: too little", code(q) == "short" and entry(q)["problem"]["low"][0]["have"] == 0, entry(q))

# two spools of the same
for on, want in ((True, None), (False, "short")):
    q = fresh()
    rig.report["home_flag"] = 1 << 10 if on else 0
    slots(green(remain=1), green(1, remain=50))
    ok(f"the AMS goes on with the other one, if it is set to: {on}", code(q) == want, entry(q))
rig.report.pop("home_flag")

# color, nozzle
q = fresh()
slots(tray(0, color="FF0000FF"))
ok("another color", code(q) == "color" and entry(q)["mismatch"])
go(.3)
ok("told ahead", [p[1] for p in pushes] == ["Filament for the planned print not loaded: {0}"], pushes)
due(q)
look()
ok("does not start for that", not rig.sent and rig.last()[1][1] == planned.NO_MATCH and entry(q)["stuck"], rig.last())
q = fresh()
sizes, bambu.nozzle_sizes = bambu.nozzle_sizes, lambda s: [0.2]
meta, planned_check.archive.meta = planned_check.archive.meta, lambda sha: {**meta(sha), "nozzles": [0.4]}
ok("another nozzle", code(q) == "nozzle" and entry(q)["problem"]["size"] == "0.4", entry(q))
bambu.nozzle_sizes, planned_check.archive.meta = sizes, meta
two = [{"gid": 0, "type": "PLA", "color": "#00AE42", "label": "PLA", "side": 1, "have_g": 500, "same": []}]
ok("at the other nozzle", planned_check._filament(FILE, two, {1: 2}, {}, {}, True) == {"code": "side"})
ok("at the right one", planned_check._filament(FILE, two, {1: 1}, {}, {}, True) is None)

# out of sight nobody knows
q = fresh()
slots(green(remain=1))
go(.3)
rig.online(False)
go(.5)
ok("the printer is off: the notice stays", len(bell()) == 1 and len(pushes) == 1, bell())

# a replacement color that is not loaded, the original one is
q = fresh()
rig.change(q, prefer={"1": RED})
e = entry(q)
ok("asks", e["problem"]["code"] == "prefer" and e["problem"]["ids"] == [1] and e["problem"]["products"] == [RED], e)
go(23.5)
ok("told an hour before, by name", len(pushes) == 1 and pushes[0][1].startswith("Replacement color") and pushes[0][2][1].startswith("PLA Basic"), pushes)
due(q)
look()
ok("without an answer it does not start", not rig.sent and rig.last()[1][1] == "The replacement color is not loaded" and entry(q)["held"] == "p2", rig.last())
ok("and no button starts it", refused(queue.start_next, "p2"))
rig.change(q, prefer={})
ok("the original one", entry(q)["ready"] == "p2" and not entry(q).get("problem"), entry(q))
q = fresh()
rig.change(q, prefer={"1": RED})
new_spool(RED, ams_bound=1, ams_slot="AMS 1 · Slot 2", printer_id="p2", status="in_use", remain_pct=90)
slots(green(), {**tray(1, color="C12E1FFF"), **NO_CHIP})
ok("now it is loaded", not entry(q).get("problem"), entry(q))
due(q)
look()
ok("and it is printed with it", len(rig.sent) == 1, rig.last())

q = fresh()
rig.sql("DELETE FROM spools")
rig.change(q, prefer={"1": RED})
slots(green(), tray(1, color="C12E1FFF"))
ok("something red nobody named does not count, the original color would be printed", code(q) == "prefer", entry(q))

got = planned_check._filament([*FILE, {**FILE[0], "id": 2, "color": "#FFFFFF"}],
                              [{**two[0], "gid": g, "color": c, "product_id": n} for g, c, n in ((0, "#00AE42", 7), (1, "#FFFFFF", 8), (2, "#000000", 9))], {}, {"1": RED}, {}, True)
ok("to choose: not the spool another color of the file needs", got["choose"] == {1: [7, 9]}, got)

# every text is there
ok("the notices are the ones translated", all(t in open("tools/i18n.py", encoding="utf-8").read() for t in {p[1] for p in pushes}))
done()
