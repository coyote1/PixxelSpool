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
ok("A1 mini, X1E", (bambu.heat_max("A1 mini"), bambu.heat_max("X1E")) == ({"nozzle": 300, "bed": 80, "chamber": 65}, {"nozzle": 320, "bed": 120, "chamber": 60}))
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

# ------------------------------------------------------------ messages about a module that are not only about its own jobs
TEXTS = {"hms": {"0300950000010003": "Laser Module overheating", "0300D00000010003": "The cutting module cable has come loose; please check the cable connection."},
         "err": {"050080C8": "Remove the cutting mat and install the build plate before continuing.",
                 "050080C6": "Remove the build plate and install the cutting mat before continuing.",
                 "05004039": "The current task does not allow the installation of the laser/cutting module, and the task has been halted.",
                 "0500C032": "Laser/Cutting module connected to the toolhead. The drying process has been automatically stopped.",
                 "0300804F": "The loading/unloading process is currently ongoing. Please stop the process or remove the laser/cutting module."}}
hms._texts = lambda dev, lang: TEXTS
shows = lambda err=0, h=(): [m["ecode"] for m in hms.decode(list(h), err, "31BTEST", "en")]
for code in ("050080C8", "05004039", "0500C032", "0300804F"):
    ok(f"shown: {TEXTS['err'][code]}", shows(int(code, 16)) == [code], shows(int(code, 16)))
ok("overheating is shown", shows(h=[{"attr": 0x03009500, "code": 0x00010003}]) == ["0300950000010003"])
ok("what a cutting job asks stays out", shows(0x050080C6, [{"attr": 0x0300D000, "code": 0x00010003}]) == [])
(db.DATA_DIR / "hms-31B-actions.json").write_text(json.dumps({"050080C8": [2, 5]}))
ok("and it can be answered", hms.answers(0x050080C8, "31BTEST", "pause") == [2, 5], hms.answers(0x050080C8, "31BTEST", "pause"))

# ------------------------------------------------------------ numbers that cannot be
sees = lambda **k: [bambu.job({"print": {"gcode_state": "RUNNING", **k}})[x] for x in ("progress", "remaining_min")]
ok("below zero", sees(mc_percent=-1, mc_remaining_time=-1) == [0, None], sees(mc_percent=-1, mc_remaining_time=-1))
ok("above 100", sees(mc_percent=255, mc_remaining_time=7) == [100, 7], sees(mc_percent=255, mc_remaining_time=7))
ok("nothing or nonsense", sees() == sees(mc_percent=None, mc_remaining_time="x") == [None, None])
ok("as usual", sees(mc_percent=40, mc_remaining_time=12) == [40, 12] and sees(mc_percent=100, mc_remaining_time=0) == [100, 0])

# ------------------------------------------------------------ loading and unloading: only slots that are there
for model, raw in (("A1", a1), ("H2C", h2c)):
    t, sent = printer(model, raw())
    ok(f"{model}: no such AMS", [ctl(action=act, entity=f"bambu:{g}") for act in ("load", "unload") for g in (4, 12, 130)] == ["Only AMS slots"] * 6 and not sent, sent)
    t.raw["print"]["ams"]["ams"][0]["tray"][2] = {"id": "2"}
    ok(f"{model}: those that are there", [ctl(action="load", entity=f"bambu:{g}") for g in (1, 2)] == ["", ""] and [x["print"]["target"] for x in sent] == [1, 2], sent)
# what is in the way of it, for every command that moves something: not while it prints, prepares or pauses, nor unknown or not connected
MOVES = [(control.printer_ctl, dict(action="load", entity="bambu:0")), (control.printer_ctl, dict(action="unload", entity="bambu:0")), (control.printer_ctl, dict(action="extrude", value=10)),
         (control.printer_ctl, dict(action="calibrate", steps=["bed"])), (control.printer_ctl, dict(action="hotends")), (control.printer_ctl, dict(action="rack", to="a")),
         (control.printer_move, dict(axis="Z", step=10)), (control.printer_home, {}), (control.printer_reread, dict(entity="bambu:0"))]
for what, change in [(s, {"gcode_state": s}) for s in ("RUNNING", "PREPARE", "SLICING", "PAUSE", "INIT", "")] + [("not fresh", None), ("not connected", None)]:
    t, sent = printer("H2C", h2c(nozzle_temper=250, **(change or {})))
    t.move_axis = t.go_home = lambda *a, **k: sent.append(a) or {"ok": True, "reason": ""}
    t.fresh = what != "not fresh"
    if what == "not connected":
        t.state["status"] = "error"
    let = [k for call, k in MOVES if not said((lambda p, c=call: c(REQ, p)) if call in (control.printer_ctl, control.printer_move) else call, **k)]
    ok(f"nothing moves: {what or 'no state'}", not let and not sent, (let, sent))
done()
