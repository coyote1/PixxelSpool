"""The server's clock is set back an hour: the scale at a printer still sees that its spool is gone or stays, and a scanned spool
waits five minutes for its AMS slot, not an hour and five minutes."""
from types import SimpleNamespace
from helper import Clock, begin, done, new_spool, ok, spool
from filament_tool import scales, wireless_reader as wr
from filament_tool.api import machines, readers


class Wall(Clock):
    back = 0

    def time(self):
        return super().time() - self.back


begin()
clock = scales.time = machines.time = wr.time = Wall()
me = wr.pair(wr.new_code()["code"], "Scale", "0.9.4-esphome", "PixxelScale neo (ESP32)")
UID = "A1B2C3D4"
s = new_spool(tray_uid="NFC-" + UID, tag_uid=UID, remain_pct=90, opened_at="2026-01-01", weighed=1)
readers.printers["p9"] = SimpleNamespace(state={"job": {"state": "idle"}, "trays": [{"name": "External spool", "loaded": False}]}, cfg={},
                                         snapshot=lambda: {})
wr.keep(wr.entry(me["id"]), at={"printer": "p9", "slot": "External spool"})
scales.on_assigned = scales.on_cleared = lambda tray: None


def hello(on):
    r, b = wr.entry(me["id"]), {"kind": "scale", "fw": "0.9.4", "cell": "ok", "calibrated": True, "on": on, "grams": 700 if on else 0,
                                "steady": True, **({"uid": UID} if on else {})}
    wr.hello(r, b)
    scales.heard(r, b)


scales.scanned(me["id"])
scales.arrived(wr.entry(me["id"]), UID, {"tray_uid": "NFC-" + UID}, 700)
clock.back = 3600
clock.go(20)
hello(True)
ok("stays there: the printer's spool", spool(s)["ams_slot"] == "External spool", spool(s))
hello(False)
clock.back = 7200
clock.go(16)
hello(False)
clock.go(16)
hello(False)
ok("gone: no longer at the printer", spool(s)["ams_slot"] is None and not wr.entry(me["id"]).get("on"), spool(s))

machines.may_go_in(s)
clock.go(100)
clock.back += 3600
ok("waits for its slot", machines.waits_for(s) == 200, machines.waits_for(s))
clock.go(201)
ok("... no longer", machines.waits_for(s) == 0, machines.waits_for(s))
done()
