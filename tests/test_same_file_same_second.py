"""Two printers begin the same file in the same second (two planned prints, PixxelSpool sends them without an id), or both print it already
when PixxelSpool starts: two prints, each taken off its own spool and told."""
from helper import Clock, begin, clear, done, new_spool, notes, ok, printer, prints, spool, step, tray, unit, used, watcher
from filament_tool import bambu, watcher as watching

begin()
S1 = "AMS 1 · Slot 1"
ONE = unit(tray(0), {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1")
VASE = dict(subtask_id="0", task_id="0", subtask_name="Vase", gcode_file="Vase.3mf", mapping=[0], ams=ONE)
PIDS, GRAMS = ("a", "b", "c"), (100, 50, 20)


def printers() -> list:
    return [printer(pid, weights={S1: g}, alone=pid == "a") for pid, g in zip(PIDS, GRAMS)]


def look(ps, w, **k) -> None:
    for p in ps:
        step(p, w, **k)


for name, seen, restart in (("begun in the same second", True, False), ("... PixxelSpool starts anew in the middle", True, True), ("both print already when it starts", False, False)):
    clear()
    watching.time = bambu.time = clock = Clock()        # it stands still: everything in one second
    ids = [new_spool(remain_pct=100, weighed=1, ams_slot=S1, ams_bound=1, printer_id=pid, status="in_use") for pid in PIDS]
    ps, w = printers(), watcher()
    if seen:
        look(ps, w, gcode_state="IDLE", ams=ONE)
        look(ps, w, gcode_state="PREPARE", mc_percent=0, **VASE)
    look(ps, w, gcode_state="RUNNING", mc_percent=50, **VASE)
    if restart:
        clock.go(60)
        ps, w = printers(), watcher()
        look(ps, w, gcode_state="RUNNING", mc_percent=60, **VASE)
    look(ps, w, gcode_state="FINISH", mc_percent=100)
    look(ps, w, gcode_state="FINISH", mc_percent=100)
    ok(f"{name}: each is booked on its own spool", sorted(used(x)[0] for x in prints()) == [(i, g) for i, g in zip(ids, GRAMS)], [used(x) for x in prints()])
    ok("... once, and comes off", [spool(i)["remain_pct"] for i in ids] == [100 - g / 10 for g in GRAMS], [spool(i)["remain_pct"] for i in ids])
    ok("... each end is told", sum(n[0].startswith("Print finished") for n in notes()) == 3, notes())
done()
