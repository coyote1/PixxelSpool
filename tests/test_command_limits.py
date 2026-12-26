"""Commands to a printer that could do harm: refused in the wrong moment and out of range, also when the endpoint is called without
the page. And what the printer says about a module that concerns the filament or a print is not left out."""
import json
import time

from helper import begin, done, ok
from printer_reports import a1, h2c, printer
from filament_tool import bambu, db, hms, homeassistant, settings
from filament_tool.api import control, printfiles
from filament_tool.logic import InventoryError

begin(lan_control=True)
control.signin.adv_check = lambda: None
REQ = type("R", (), {"state": None})()


def said(call, **k) -> str:
    try:
        call({"printer": "p1", **k})
    except InventoryError as e:
        return str(e)
    return ""


ctl = lambda **k: said(lambda p: control.printer_ctl(REQ, p), **k)

# ------------------------------------------------------------ the AMS reads a tag again: it moves the filament
for state in ("RUNNING", "PREPARE", "PAUSE", "SLICING"):
    t, sent = printer("A1", a1(gcode_state=state))
    ok(f"not read again: {state}", said(control.printer_reread, entity="bambu:1") == "Not while the printer is printing" and not sent, sent)
t, sent = printer("A1", a1())
ok("read again when idle", said(control.printer_reread, entity="bambu:1") == "" and sent == [{"print": {"command": "ams_get_rfid", "ams_id": 0, "slot_id": 1}}], sent)
t.fresh = False
ok("its state is not known yet", said(control.printer_reread, entity="bambu:1") != "" and len(sent) == 1, sent)
t.fresh = True
control.start_pending["p1"] = {"at": time.time(), "state": "idle", "task": ""}
ok("a print was just sent", said(control.printer_reread, entity="bambu:1") != "" and len(sent) == 1, sent)

# ------------------------------------------------------------ the plug, right after a print was sent
settings.save({"plugs": {"p1": "switch.p1"}})
switched = []
homeassistant.switch = lambda ent, on: switched.append(on)
ok("plug: asks first, a print was just sent", said(control.printer_plug, on=False) == "The printer is printing" and not switched, switched)
control.start_pending.clear()
printfiles.reprinting.add("p1")
ok("plug: asks first, a print is being sent", said(control.printer_plug, on=False) == "The printer is printing" and not switched, switched)
ok("plug: on needs no question", said(control.printer_plug, on=True) == "" and switched == [True], switched)
ok("plug: off after a yes", said(control.printer_plug, on=False, force=True) == "" and switched == [True, False], switched)
printfiles.reprinting.clear()
ok("plug: off while it stands idle", said(control.printer_plug, on=False) == "" and switched == [True, False, False], switched)

done()
