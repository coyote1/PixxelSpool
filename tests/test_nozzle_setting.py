"""Which nozzle is in the printer: told only to printers that do not read it themselves, and only what they then report counts."""
from helper import begin, done, ok
from printer_reports import a1, h2c, printer
from filament_tool import bambu
from filament_tool.api import control
from filament_tool.logic import InventoryError

begin(lan_control=True)
bambu.NOZZLE_WAITS = (0, 0)
control.signin.adv_check = lambda: None
can = lambda model, raw: bambu.nozzle_choice(raw, model)
ALL = [["stainless_steel", .2], ["stainless_steel", .4], ["hardened_steel", .4], ["hardened_steel", .6], ["hardened_steel", .8]]
ok("A1", can("A1", a1()) == {"now": ["stainless_steel", .4], "all": ALL}, can("A1", a1()))
ok("X1 Carbon", can("X1 Carbon", {"nozzle_type": "hardened_steel", "nozzle_diameter": "0.6"})["now"] == ["hardened_steel", .6])
ok("H2C reads its own", can("H2C", h2c()) is None and can("H2C", a1()) is None)
ok("newer protocol: no command for it", can("P1S", a1(cfg="0", fun="0", aux="0", stat="0")) is None)
ok("nothing reported", can("A1", {}) is None and can("A1", a1(nozzle_type="")) is None and can("A1", a1(nozzle_type="HS01-0.4")) is None)


def a1_that(takes: bool, answer=None):
    t, sent = printer("A1", a1())

    def request(payload, wait=4):
        sent.append(payload)
        if takes:
            t.raw["print"].update({k: v if k == "nozzle_type" else str(v) for k, v in payload["system"].items() if k in ("nozzle_type", "nozzle_diameter")})
        return answer or {"ok": True, "reason": ""}
    t.request = request
    return t, sent


def said(**k) -> str:
    try:
        control.printer_ctl(type("R", (), {"state": None})(), {"printer": "p1", "action": "nozzle", **k})
    except (ValueError, InventoryError) as e:
        return str(e)
    return ""


t, sent = a1_that(True)
ok("taken over", said(type="hardened_steel", diameter=.6) == "")
ok("the message", sent == [{"system": {"command": "set_accessories", "accessory_type": "nozzle", "nozzle_type": "hardened_steel", "nozzle_diameter": .6}}], sent)
sent.clear()
ok("no such nozzle", all(said(**k) == "Invalid request" for k in (
    {"type": "stainless_steel", "diameter": .8}, {"type": "hardened_steel", "diameter": .2}, {"type": "brass", "diameter": .4},
    {"type": "hardened_steel", "diameter": "0.4"}, {"type": "hardened_steel"}, {})) and not sent, sent)
t.raw["print"]["gcode_state"] = "PAUSE"
ok("not during a print", said(type="hardened_steel", diameter=.4) == "Not while the printer is printing" and not sent)
t, sent = a1_that(False)
ok("it says yes and does nothing", "on its screen" in said(type="hardened_steel", diameter=.6) and len(sent) == 1)
t, sent = a1_that(False, {"ok": False, "reason": "no", "serial": ""})
ok("it says no", said(type="hardened_steel", diameter=.6) == "The printer refused the command")
t, sent = printer("H2C", h2c())
ok("H2C", said(type="hardened_steel", diameter=.4) == "Invalid request" and not sent)

# the printer answers this one in "system"
r = bambu.reply_of({"system": {"command": "set_accessories", "sequence_id": "7", "result": "failed", "reason": "busy"}})
ok("its answer", r == ("7", "FAILED", "busy", None), r)
r = bambu.reply_of({"print": {"command": "print_option", "sequence_id": 8, "result": "success"}})
ok("an answer in print", r[:2] == ("8", "SUCCESS"))
ok("a report is no answer", bambu.reply_of({"print": {"command": "push_status", "result": "x"}}) is None
   and bambu.reply_of({"system": {"command": "ledctrl", "sequence_id": "1"}}) is None and bambu.reply_of({"print": {"mc_percent": 1}}) is None)
r = bambu.reply_of({"print": {"command": "extrusion_cali_get", "sequence_id": "9", "filaments": []}})
ok("the table of profiles", r[1] == "SUCCESS" and r[3]["filaments"] == [])

done()
