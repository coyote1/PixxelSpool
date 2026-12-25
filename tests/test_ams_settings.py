"""The settings of the AMS: only what the printer reports is offered, and changing one leaves the others as they are."""
from helper import Client, begin, done, ok
from printer_reports import a1, h2c, printer
from filament_tool import bambu
from filament_tool.api import machines, signin

begin(lan_control=True)
signin.adv_check = lambda: None
shown = lambda model, raw: {o["key"]: o["on"] for o in bambu.ams_settings(raw, model)}
AMS = {"id": "0", "info": "1", "humidity_raw": "30", "temp": "25", "tray": []}
p1s = {"home_flag": 1 << 7, "ams": {"ams": [AMS], "insert_flag": False, "power_on_flag": True}}
# the H2C estimates by itself (fun2 bit 6), it has no switch for that
ok("H2C", shown("H2C", h2c()) == {"insert": True, "power_on": True, "refill": True}, shown("H2C", h2c()))
ok("H2C, off", shown("H2C", h2c(cfg="C0281FDA98")) == {"insert": False, "power_on": False, "refill": True})
ok("A1 with an AMS lite", shown("A1", a1()) == {"power_on": False, "refill": True, "air": True}, shown("A1", a1()))
ok("A1 that knows no air print detection", "air" not in shown("A1", a1(home_flag=1 << 10)))
ok("A1 with a real AMS", shown("A1", a1(ams={"ams": [AMS], "insert_flag": True, "power_on_flag": True}))
   == {"insert": True, "power_on": True, "remain": False, "refill": True}, shown("A1", a1(ams={"ams": [AMS], "insert_flag": True, "power_on_flag": True})))
ok("P1S", shown("P1S", p1s) == {"insert": False, "power_on": True, "remain": True, "refill": False}, shown("P1S", p1s))
ok("no AMS, no settings", shown("A1", a1(ams={"ams": [], "insert_flag": True})) == {})
ok("nothing reported, nothing shown", shown("P1S", {"ams": {"ams": [AMS]}}) == {}, shown("P1S", {"ams": {"ams": [AMS]}}))

t, sent = printer("P1S", p1s)
t.control("ams_option", {"key": "insert", "on": True})
t.control("ams_option", {"key": "remain", "on": False})
three = lambda start, put, remain: {"print": {"command": "ams_user_setting", "ams_id": -1, "startup_read_option": start,
                                              "tray_read_option": put, "calibrate_remain_flag": remain}}
ok("the others stay as they are, also one changed a moment ago", sent == [three(True, True, True), three(True, True, False)], sent)
t._held.clear()
t.control("ams_option", {"key": "power_on", "on": False})
ok("long after that its report counts", sent[-1] == three(False, False, True), sent[-1])
t, sent = printer("A1", a1())
t.control("ams_option", {"key": "refill", "on": False})
t.control("ams_option", {"key": "air", "on": False})
t.control("ams_option", {"key": "power_on", "on": True})
ok("A1", sent == [{"print": {"command": "print_option", "auto_switch_filament": False}},
                  {"print": {"command": "print_option", "air_print_detect": False}}, three(True, True, False)], sent)
sent.clear()


def wrong(**a) -> bool:
    try:
        t.control("ams_option", a)
    except ValueError:
        return not sent
    return False


ok("not what it does not report", wrong(key="insert", on=True) and wrong(key="remain", on=True) and wrong(key="x", on=True))
ok("only on or off", wrong(key="refill", on="off") and wrong(key="refill"))

# over the page: also while it prints, never with the key of Home Assistant or without advanced control
from filament_tool.main import app
bambu.get = lambda p: {"id": p, "ip": "x", "serial": "", "on": True}
c = Client(app)
t.raw["print"]["gcode_state"] = "RUNNING"
post = lambda **k: c.post("/api/printer/ctl", json={"printer": "p1", "action": "ams_option", "key": "refill", "on": True, **k}, headers={"origin": "http://127.0.0.1:8000"})
r = post()
ok("while it prints", r.status_code == 200 and sent == [{"print": {"command": "print_option", "auto_switch_filament": True}}], (r.text, sent))
ok("in the card", [o["key"] for o in machines._printer_card("p1", t)["ctl"]["ams"]] == ["power_on", "refill", "air"])
t.raw["print"]["flag3"] |= 1 << 4       # developer mode off
r = post()
ok("a printer that only takes signed commands", r.status_code >= 400 and len(sent) == 1, (r.status_code, r.text, sent))

done()
