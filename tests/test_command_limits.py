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

# ------------------------------------------------------------ temperatures: what the model can do
OUT = "Temperature out of range"
for model, raw, part, top in (("A1", a1, "nozzle", 300), ("A1", a1, "bed", 100), ("P1S", a1, "bed", 100), ("X1 Carbon", a1, "nozzle", 300),
                              ("X1 Carbon", a1, "bed", 120), ("H2C", h2c, "nozzle", 350), ("H2C", h2c, "bed", 120)):
    t, sent = printer(model, raw())
    ok(f"{model} {part}: {top} at most", ctl(action="temp", part=part, nozzle=0, value=top) == "" and len(sent) == 1, sent)
    ok(f"{model} {part}: not above", [ctl(action="temp", part=part, nozzle=0, value=v) for v in (top + 1, -1, 1e9)] == [OUT] * 3 and len(sent) == 1, sent)
    shown = {h["part"]: h["max"] for h in bambu.printer_view(t.snapshot(), model)["ctl"]["heat"]}
    ok(f"{model} {part}: the page knows it", shown[part] == top, shown)
t, sent = printer("A1", a1())
ok("no heated chamber", ctl(action="temp", part="chamber", value=40) != "" and not sent, sent)
raw = h2c()
raw["device"]["ctc"] = {"info": {"temp": 30}}
t, sent = printer("H2C", raw)
ok("a heated chamber", ctl(action="temp", part="chamber", value=65) == "" and ctl(action="temp", part="chamber", value=66) == OUT
   and sent == [{"print": {"command": "set_ctt", "ctt_val": 65}}], sent)
t, sent = printer("H2C", h2c())
ok("the left nozzle", ctl(action="temp", part="nozzle", nozzle=1, value=200) == "" and sent[0]["print"]["extruder_index"] == 1, sent)
ok("no such nozzle", ctl(action="temp", part="nozzle", nozzle=2, value=200) != "" and len(sent) == 1, sent)

done()
