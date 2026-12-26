"""The scale is put at another place (or removed) while one of its messages is being answered: that one counts for the new place."""
from types import SimpleNamespace
from helper import Clock, begin, done, new_spool, ok, spool
from filament_tool import scales, wireless_reader as wr
from filament_tool.api import machines, readers

begin()
clock = scales.time = machines.time = Clock()
me = wr.pair(wr.new_code()["code"], "Scale", "0.9.4-esphome", "PixxelScale neo (ESP32)")
UID, AT = "A1B2C3D4", {"printer": "p9", "slot": "External spool"}
s = new_spool(tray_uid="NFC-" + UID, tag_uid=UID, remain_pct=90, opened_at="2026-01-01", weighed=1)
readers.printers["p9"] = SimpleNamespace(state={"job": {"state": "idle"}, "trays": [{"name": "External spool", "loaded": False}]}, cfg={},
                                         snapshot=lambda: {})
told = []
scales.on_assigned = told.append
HELLO = {"kind": "scale", "fw": "0.9.4", "cell": "ok", "calibrated": True, "on": True, "grams": 700, "steady": True, "uid": UID}
entry = lambda: wr.entry(me["id"])


def begun() -> dict:
    """A message of the scale came in, its answer is still to be worked out."""
    r = wr.authenticate("Bearer " + me["token"])
    wr.hello(r, HELLO)
    return r


wr.keep(entry(), at=AT)
scales.scanned(me["id"])
scales.arrived(begun(), UID, {"tray_uid": "NFC-" + UID}, 700)
ok("hangs at the printer, not its spool yet", entry()["on"].get("seat") and not spool(s)["ams_slot"], entry())
clock.go(20)
r = begun()
scales.place(me["id"], None)
scales.heard(r, HELLO)
ok("moved away: not the printer's spool", not spool(s)["ams_slot"] and not told, (spool(s), told))
ok("... and it stands on its own", not entry().get("at") and entry()["on"]["spool"] == s, entry())

r = begun()
scales.place(me["id"], AT)
scales.heard(r, {**HELLO, "on": False, "grams": 0})
ok("moved to the printer: still there", entry().get("at") == AT, entry())

r = begun()
wr.remove(me["id"])
ok("removed: no answer", scales.heard(r, HELLO) == {} and scales.arrived(r, UID, {"tray_uid": "NFC-" + UID}, 700) == {"weigh": "invalid"})
done()
