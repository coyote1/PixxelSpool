"""A print that stops: told each time, also when a long print stops twice at the same percent (tried again, and the filament is
stuck again). With the camera picture also when the error is told in the same message."""
import sqlite3
from helper import ROOT, Clock, begin, clear, done, ok, printer, step, tray, unit, watcher
from filament_tool import hms, push
from filament_tool import watcher as W

begin()
hms._texts = lambda dev, lang: {"hms": {}, "err": {"07008003": "Failed to feed the filament."}}
said = []
push.notify = lambda kind, title, args=None, level="", link="", key="", printer="", *a: said.append((title.split(":")[0], printer))
ERR = 0x07008003


def begun(number: str):
    global clock, p, w
    clear()
    W.time = clock = Clock()
    p, w = printer(), watcher()
    step(p, w, gcode_state="IDLE", mc_percent=0, print_error=0, ams=unit(tray(0)))
    for i in (5, 45):
        run(i, number)
    said.clear()


def run(pct: int, number: str) -> None:
    step(p, w, gcode_state="RUNNING", mc_percent=pct, layer_num=pct, total_layer_num=100, print_error=0, subtask_name="Vase", task_id=number, subtask_id=number)


def stop(after: float, **k) -> list:
    clock.go(after)
    said.clear()
    step(p, w, gcode_state="PAUSE", **k)
    return list(said)


for number in ("7", "0"):       # with an id of its own, and started at the printer
    begun(number)
    got = [stop(60, print_error=ERR)]
    for after in (60, 600):
        run(45, number)
        got.append(stop(after, print_error=ERR))
    ok("stuck three times at one percent: told three times, with the printer for the picture", got == [[("Print paused", "t1")]] * 3, got)
    ok("while it stands: once", stop(600, print_error=ERR) == [])
    begun(number)
    got = [stop(60)]
    run(45, number)
    got.append(stop(5))         # flickers
    run(45, number)
    got.append(stop(300))
    ok("paused, a moment later once more, and after minutes", [len(x) for x in got] == [1, 0, 1], got)
begun("7")
stop(60)
run(45, "7")
real, W.db.session = W.db.session, lambda *a, **k: (_ for _ in ()).throw(sqlite3.OperationalError("database is locked"))
try:
    w._halt("t1", "pause:7:45", clock.monotonic() + 60)
except sqlite3.OperationalError:
    pass
W.db.session = real
ok("the database was locked at that moment: the next look tells it", len(stop(60)) == 1)
sw = (ROOT / "filament_tool" / "static" / "sw.js").read_text(encoding="utf-8")
ok("it has the name of the one before, which may still stand on the phone: heard all the same", "renotify: !!d.tag" in sw)
done()
