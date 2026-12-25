"""Moving the hotend rack of the H2C: only while nothing else moves, one command at a time, and never a hotend."""
import copy
from helper import begin, done, ok
from printer_reports import a1, h2c, printer
from filament_tool import bambu
from filament_tool.api import control
from filament_tool.logic import InventoryError

begin(lan_control=True)
control.signin.adv_check = lambda: None


def rack(**k) -> dict:
    """The H2C with other values in its holder."""
    raw = copy.deepcopy(h2c())
    raw["device"]["holder"].update(k)
    return raw


def with_(path, value) -> dict:
    raw = copy.deepcopy(h2c())
    raw["device"]["nozzle"].update({path: value}) if path == "state" else raw.update({path: value})
    return raw


place = bambu.rack_place
ok("in the middle", place(h2c()) == {"at": "home", "ok": True}, place(h2c()))
ok("a row is up", place(rack(pos=1))["at"] == "a" and place(rack(pos=2))["at"] == "b")
ok("no rack", place(a1()) is None and place({}) is None and place({"device": {"holder": "x"}}) is None)
ok("a place it does not know", place(rack(pos=0)) is None and place(rack(pos=None)) is None and place(rack(pos=4)) is None)
ok("not calibrated", place(rack(info=0)) is None and place(rack(info2=0)) is None)
ok("a rack of another kind", place(rack(info2=0b11)) is None and place(rack(info2=1)) == {"at": "home", "ok": True})
ok("busy", not any(place(r)["ok"] for r in (rack(stat=7), rack(stat=None), with_("state", 0x310), with_("ams_status", 0x103), with_("upgrade_state", {"dis_state": 2}))))


def said(**k) -> str:
    try:
        control.printer_ctl(type("R", (), {"state": None})(), {"printer": "p1", "action": "rack", **k})
    except (ValueError, InventoryError) as e:
        return str(e)
    return ""


for raw, to, n in ((h2c(), "a", 1), (h2c(), "b", 2), (rack(pos=1), "home", 0), (rack(pos=2), "a", 1)):
    t, sent = printer("H2C", raw)
    ok(f"to {to}", said(to=to) == "" and sent == [{"print": {"command": "nozzle_holder_ctrl", "action": n}}], sent)
t, sent = printer("H2C", h2c())
ok("nothing else", all(said(**k) == "Invalid request" for k in ({"to": "home"}, {"to": "c"}, {"to": 1}, {"to": ["a"]}, {})) and not sent)
ok("a double tap moves once", said(to="a") == "" and "busy" in said(to="a") and "busy" in said(to="b") and len(sent) == 1)
try:
    t.control("hotends", {})
    late = ""
except ValueError as e:
    late = str(e)
ok("nor does it read the hotends then", "busy" in late and len(sent) == 1)
t._rack_until = 0
ok("later again", said(to="b") == "" and len(sent) == 2)
t.raw["print"]["device"]["holder"].update(pos=2)      # it says that it is there
ok("arrived: the next one at once", said(to="home") == "" and len(sent) == 3)
ok("but only once", "busy" in said(to="a") and len(sent) == 3)
t, sent = printer("H2C", rack(stat=7))
ok("not while it moves", "busy" in said(to="a") and not sent)
for state in ("RUNNING", "PAUSE", "PREPARE"):
    t, sent = printer("H2C", h2c(gcode_state=state))
    ok(f"not during a print: {state}", "printing" in said(to="a") and not sent)
t, sent = printer("A1", a1())
ok("A1", said(to="a") == "Invalid request" and not sent)
ok("Home Assistant", "rack" not in control.CTL_HA and "rack" not in control.CTL_PRINTING)

done()
