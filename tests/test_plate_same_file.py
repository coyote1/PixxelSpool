"""The build plate was said to be empty, and "Don't show again" is on: that holds until something is printed, also when it is the same file
once more. PixxelSpool sends prints without an id of their own, so the printer calls both the same."""
from helper import Clock, Queue, done, ok
from filament_tool import logic, planned
from filament_tool.api import printfiles

rig = Queue()
planned.time = clock = Clock(running=True)
P = rig.report


def silent(q=None) -> bool:
    """Planned without the question: does the yes from before count?"""
    q = q or rig.add()
    rig.change(q, start_at=clock.time() + 3600, on="p2", clear=True, asked=False)
    return rig.entry(q)["clear"]


def said(task: str = "0") -> None:
    """The user says so for one planned print, and takes that out of the queue again."""
    rig.reset()
    P.update(task_id=task, subtask_id=task, subtask_name="Vase")
    rig.look()
    rig.queue.queue_remove(rig.plan())


said()
rig.look()
ok("nothing printed since: not asked again", planned.said_empty("p2") and silent())
said()
for s in ("RUNNING", "FINISH"):
    P.update(gcode_state=s)
    rig.look()
ok("the same file once more: asked again", not planned.said_empty("p2") and not silent())
said()
for _ in range(3):
    clock.go(200)
    rig.look()
ok("ten minutes with nothing printed: still empty", planned.said_empty("p2") and silent())
clock.go(3600)
ok("an hour nobody looked (PixxelSpool or the printer was off): asked again", not planned.said_empty("p2") and not silent())
rig.look()
ok("... also after the next look", not planned.said_empty("p2") and not silent())
said()
P.update(task_id="0", subtask_id="0", subtask_name="", gcode_state="IDLE")       # switched on just now: it names no last print
q = rig.plan()
rig.change(q, start_at=clock.time() + 7200, on="p2", clear=True, asked=False)
ok("only the time of a planned print changed: its own yes stays", rig.entry(q)["clear"])
said("300")
clock.go(3600)
ok("a print with an id of its own tells them apart by that", planned.said_empty("p2") and silent())
said()
P.update(gcode_state="RUNNING")
rig.online(False)
clock.go(3600)
rig.look()
P.update(gcode_state="FINISH")
rig.online()
rig.look()
ok("printed out of sight: asked again", not planned.said_empty("p2") and not silent())

# a start window stands open, its hook "the build plate is empty" is set
def start(mark) -> str:
    try:
        printfiles.send_print(rig.file, {"printer": "p2", "plate": 1, "slots": {"1": 0}, "mark": mark})
    except logic.InventoryError as e:
        return str(e)
    rig.control.start_pending.clear()
    return ""


seen = lambda: printfiles.archive_plan(rig.file)["printers"][0]["mark"]
said()
rig.printer._changed()
mark = seen()
ok("nothing printed meanwhile: it starts", start(mark) == "" and seen() == mark, seen())
for s in ("RUNNING", "FINISH"):
    P.update(gcode_state=s)
    rig.printer._changed()
rig.sent.clear()
ok("the same file was printed meanwhile: it does not", start(mark) == planned.NOT_CLEAR and not rig.sent and seen() != mark, (rig.sent, seen()))
planned.time = __import__("time")
done()
