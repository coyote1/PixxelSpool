"""A spool with a sticker tag is scanned, then the computer PixxelSpool runs on goes to sleep. Hours later another spool is in the
AMS: it is not taken for the scanned one, also when time.monotonic() stood still while the computer slept (Mac, Linux)."""
from helper import Clock, begin, done, new_spool, ok, printer, report, spool, tray, unit
from filament_tool.api import machines


class Sleeper(Clock):
    slept = 0

    def monotonic(self):
        return super().monotonic() - self.slept


begin()
clock = machines.time = Sleeper()
s = new_spool(tray_uid="NFC-A1B2C3D4", tag_uid="A1B2C3D4")
p = printer("p1")
EMPTY = [{"id": str(i)} for i in range(4)]
amss = lambda filled: report(p, gcode_state="IDLE", ams=unit(*[tray(i) if i in filled else EMPTY[i] for i in range(4)], bits=f"{sum(1 << i for i in filled):x}"))
amss([0])

machines.may_go_in(s)
clock.go(100)
amss([0, 1])
ok("put in after 100 s: assigned", spool(s)["ams_slot"] == "AMS 1 · Slot 2", spool(s))
amss([0])

machines.may_go_in(s)
clock.go(60)
clock.go(3 * 3600)
clock.slept = 3 * 3600
ok("three hours asleep: it no longer waits", machines.waits_for(s) == 0, machines.waits_for(s))
amss([0, 1])
ok("... and another spool in the AMS is not taken for it", spool(s)["ams_slot"] is None, spool(s))
done()
