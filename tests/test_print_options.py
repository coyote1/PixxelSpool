"""The print options: only what the printer has, read from its report, and the exact message that switches each."""
from helper import begin, done, ok
from printer_reports import a1, h2c, printer
from filament_tool import bambu
from filament_tool.api import control
from filament_tool.logic import InventoryError

begin(lan_control=True)
control.signin.adv_check = lambda: None
bits = lambda *b: f"{sum(1 << x for x in b):X}"
all_ = lambda model, raw: {o["key"]: (o["on"], o.get("level"), o.get("levels")) for o in bambu.print_options(raw, model)}
NEW = ("door", "purify", "idle_heat", "keep_files", "blob_smart", "airflow", "auto_recovery")

# ------------------------------------------------------------ what is there
o = all_("H2C", h2c())
ok("H2C door", o["door"] == (True, "tell", ["tell", "pause"]), o.get("door"))
ok("H2C air, without an exhaust fan in the report", o["purify"] == (False, None, None), o.get("purify"))
ok("H2C files and steps", o["keep_files"][0] is True and o["auto_recovery"][0] is True)
ok("H2C has neither of these", not {"idle_heat", "blob_smart", "airflow"} & o.keys())
FAN = {"device": {"airduct": {"parts": [{"id": 16}, {"id": 48}]}}}
ok("with an exhaust fan: two ways", all_("H2C", h2c(**FAN))["purify"] == (False, "inside", ["inside", "out"]))
ok("not to be changed during a print", all("purify" not in all_("H2C", h2c(gcode_state=s)) for s in ("RUNNING", "PAUSE", "PREPARE")))
o = all_("A1", a1())
ok("A1: steps, sound and tangle, nothing of the new ones", o["auto_recovery"][0] is False and not (set(NEW) - {"auto_recovery"}) & o.keys(), o)
ok("A1: the steps from home_flag", all_("A1", a1(home_flag=1 << 4))["auto_recovery"][0] is True)
ok("no report, no option", "auto_recovery" not in all_("A1", {}) and "auto_recovery" not in all_("A1", a1(support_auto_recovery_step_loss=False)))
full = {"fun": bits(12, 13, 62), "fun2": bits(4, 15, 32)}
o = all_("P2S", {**full, "cfg": bits(21, 32, 41, 43, 44 + 0)})
ok("all of them", (o["door"][:2], o["idle_heat"][0], o["airflow"][0]) == ((True, "pause"), True, True), o)
ok("the smart detection stands for the old one", "blob" not in o and "blob_smart" in o)
o = all_("P2S", {**full, "cfg": bits(20, 21, 33, 44)})
ok("slowly: shown when it is set", o["door"] == (True, "slow", ["tell", "pause", "slow"]), o["door"])
ok("heating maintenance: not to be changed", "idle_heat" not in o)
ok("by filament", o["blob_smart"] == (True, "auto", ["auto", "always"]))
o = all_("P2S", {**full, "cfg": bits(0)})
ok("all off", not any(o[k][0] for k in ("door", "idle_heat", "airflow", "blob_smart", "purify", "keep_files")))
ok("without cfg: none of them", not (set(NEW) - {"auto_recovery"}) & all_("P2S", full).keys())

# ------------------------------------------------------------ what is sent
def said(**k) -> str:
    try:
        control.printer_ctl(type("R", (), {"state": None})(), {"printer": "p1", "action": "option", **k})
    except (ValueError, InventoryError) as e:
        return str(e)
    return ""


def sends(want, raw=None, **k):
    t, sent = printer("H2C", raw or h2c(**FAN))
    why = said(**k)
    ok(f"{k}", not why and sent == [want], why or sent)


both = h2c(**{**FAN, "fun2": bits(4, 15, 32), "fun": f"{int(h2c()['fun'], 16) | 1 << 62:X}", "cfg": bits(20)})
sends({"system": {"command": "set_door_stat", "config": 2}}, key="door", on=True, level="pause")
sends({"system": {"command": "set_door_stat", "config": 1}}, key="door", on=True)
sends({"system": {"command": "set_door_stat", "config": 0}}, key="door", on=False, level="pause")
sends({"system": {"command": "print_cache_set", "config": False}}, key="keep_files", on=False)
sends({"print": {"command": "print_option", "air_purification": 1}}, key="purify", on=True, level="inside")
sends({"print": {"command": "print_option", "air_purification": 2}}, key="purify", on=True, level="out")
sends({"print": {"command": "print_option", "air_purification": 0}}, key="purify", on=False, level="out")
sends({"print": {"command": "print_option", "option": 0, "auto_recovery": False}}, key="auto_recovery", on=False)
sends({"print": {"command": "set_against_continued_heating_mode", "enable": True}}, both, key="idle_heat", on=True)
sends({"print": {"command": "print_option", "nozzle_blob_detect_v2": 2}}, both, key="blob_smart", on=True, level="auto")
sends({"print": {"command": "print_option", "nozzle_blob_detect_v2": 1}}, both, key="blob_smart", on=True, level="always")
sends({"print": {"command": "print_option", "nozzle_blob_detect_v2": 0}}, both, key="blob_smart", on=False)
sends({"print": {"command": "print_option", "air_printing_detection": True}}, both, key="airflow", on=True)
sends({"print": {"command": "print_option", "option": 1, "auto_recovery": True}}, h2c(cfg="0"), key="auto_recovery", on=True)

t, sent = printer("H2C", h2c())
for k in ({"key": "door", "on": True, "level": "slow"}, {"key": "door", "on": 1}, {"key": "door"}, {"key": "idle_heat", "on": True}, {"key": "blob_smart", "on": True},
          {"key": "airflow", "on": True}, {"key": "door", "on": True, "level": ["pause"]}, {"key": "x", "on": True}):
    ok(f"not sent: {k}", said(**k) == "Invalid request" and not sent)
t.raw["print"]["gcode_state"] = "RUNNING"
ok("the air not during a print", said(key="purify", on=True) == "Invalid request" and not sent)
t, sent = printer("A1", a1())
ok("not on the A1", all(said(key=k, on=True) == "Invalid request" for k in set(NEW) - {"auto_recovery"}) and not sent)

done()
