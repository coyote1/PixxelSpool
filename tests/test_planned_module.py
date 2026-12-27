"""A planned print while the laser or cutting module sits on the toolhead (H2 series): it waits, and starts once the module is off
and somebody has said that the build plate is empty."""
from helper import Queue, done, notes, ok, refused
from filament_tool import planned, planned_check, printerfiles
from filament_tool.api import printfiles

rig = Queue()
planned_check.NIGHT = (24, 0)
ON, OFF = ({"type": t, "ext_tool": {"type": x, "mount": m}} for t, x, m in ((4, "CP00", 1), (1, "", 0)))
P = rig.report
row = lambda q: (rig.sql("SELECT start_at, clear, hold FROM queue WHERE id=?", q) or [(None, None, None)])[0]
said = lambda: [n[0] for n in notes()]


def module(on: bool, job: int = 0) -> None:
    P.update(device=ON if on else OFF, **({"task_id": str(job), "subtask_id": str(job)} if job else {}))


def fresh(**k) -> int:
    rig.reset()
    module(False)
    P.update(gcode_file="/data/Metadata/plate_1.gcode", total_layer_num=90)
    return rig.plan(**k)


q = fresh()
module(True, 200)
rig.due(q, -1800)
rig.look()
rig.look()
ok("half an hour before: told once to take it off", len(said()) == 1 and "Take the module off" in said()[0], notes())
ok("the queue shows it", rig.entry(q)["module"] and not rig.entry(q)["clear"] and not rig.entry(q)["waits"], rig.entry(q))
ok("the build plate cannot be confirmed yet", refused(rig.change, q, clear=True))
rig.due(q)
rig.look()
rig.look()
ok("its time has come: it waits and says so once", not rig.sent and row(q)[0] and len(said()) == 2 and "waits" in said()[1], notes())
rig.due(q, 5 * 3600)
rig.look()
ok("hours later it still waits", not rig.sent and row(q)[0] and rig.entry(q)["waits"] and len(said()) == 2, (row(q), notes()))
planned._seen.clear()       # a restart: what it waits for is in the database
P.update(gcode_state="RUNNING", gcode_file="cutter_unmount.gcode", subtask_name="cutter_unmount.gcode", total_layer_num=0, task_id="201", subtask_id="201")
module(False)
rig.look()
ok("while it is taken off: it waits", row(q)[0] and rig.entry(q)["module"] and len(said()) == 2, notes())
P.update(gcode_state="FINISH")
rig.look()
rig.look()
ok("off: asked once for the build plate, nothing starts", not rig.sent and len(said()) == 3 and "Is the build plate empty" in said()[2], notes())
rig.online(False)
rig.look()
rig.online()
ok("out of sight for a moment: it goes on waiting", bool(row(q)[0]), notes())
rig.change(q, clear=True)
rig.look()
ok("confirmed: it starts", len(rig.sent) == 1 and row(q)[0] is None, (rig.sent, row(q), notes()))

q = fresh()
module(True, 210)
rig.due(q)
rig.look()
module(False)
rig.look()
ok("taken off without a job of the printer: asked all the same", not rig.sent and row(q)[1] is None and "Is the build plate empty" in said()[-1], (row(q), notes()))
rig.ams["tray"][0]["tray_color"] = "FF0000FF"
rig.change(q, clear=True)
rig.look()
ok("confirmed, but another color is loaded: not started, and it says why", not rig.sent and row(q)[0] is None and "not started" in said()[-1], notes())

q = fresh()
module(True)
rig.due(q)
rig.look()
rig.change(q, prefer={"1": 1})      # a replacement color is chosen while it waits
module(False)
rig.due(q, 5 * 3600)
rig.look()
ok("a color chosen meanwhile: it still waits", bool(row(q)[0]) and rig.entry(q)["waits"] and "Is the build plate empty" in said()[-1], (row(q), notes()))

q = fresh()
module(True, 215)
rig.due(q)
rig.look()
module(False)
rig.due(q, 5 * 3600)
rig.look()
start, rig.printer.start_print = rig.printer.start_print, lambda *a: {"ok": False, "reason": "nope"}
why = refused(printfiles.send_print, rig.file, {"plate": 1, "printer": "p2", "queue": q, "slots": {"1": 0}})
rig.printer.start_print = start
rig.look()
ok("started by hand and refused by the printer: it goes on waiting", why and row(q)[0] and rig.entry(q)["waits"] and "Is the build plate empty" in said()[-1], (why, row(q), notes()))

q = fresh()
module(True, 220)
rig.change(q, start_at=planned.time.time() + 3600, on="p2", clear=True)
module(False)
ok("a yes given while the module was on does not count for the next plans", not row(q)[1] and not planned.said_empty("p2"), row(q))
rig.change(q, start_at=planned.time.time() + 3600, on="p2", clear=True)
ok("one given afterwards does", row(q)[1] and planned.said_empty("p2"), row(q))

q = fresh()
rig.due(q)
rig.look()
ok("without a module: as ever", len(rig.sent) == 1, notes())
rig.reset()
module(False)
q = rig.add()
ok("next in the queue: ready", rig.entry(q)["ready"] == "p2", rig.entry(q))
module(True)
ok("not with the module on", not rig.entry(q).get("ready") and refused(rig.queue.start_next, "p2") and not rig.sent, rig.entry(q))
# by hand it does not start either, as with the button at the printer
q = fresh()
hand = lambda: printfiles.send_print(rig.file, {"printer": "p2", "plate": 1, "slots": {"1": 0}, "queue": q})
module(True, 400)
ok("started from the window with the module on: refused", refused(hand) and not rig.sent and row(q)[0], rig.sent)
module(False)
upload = printerfiles.upload_print_file
printerfiles.upload_print_file = lambda *a, **k: module(True) or "/cache/x.gcode.3mf"
ok("put on while the file was sent: refused", refused(hand) and not rig.sent and row(q)[0], rig.sent)
printerfiles.upload_print_file = upload
module(False)
ok("off: it starts", hand() == {"ok": True} and len(rig.sent) == 1, rig.sent)
done()
