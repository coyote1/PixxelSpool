"""The build plate was said to be empty, and "Don't show again" is on: that holds until something is printed, also when it is the same file
once more. PixxelSpool sends prints without an id of their own, so the printer calls both the same."""
from helper import Clock, Queue, done, ok
from filament_tool import planned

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
planned.time = __import__("time")
done()
