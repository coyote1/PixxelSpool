"""What Home Assistant hears about a printer besides the print: why it paused, the humidity of each AMS and the drying that runs."""
from helper import Client, done, ok
from plans import fresh, machine, tray
from filament_tool import main, settings
from filament_tool.api import hass


def unit(i, hum, left=0, **k):
    return {"id": str(i), "info": "1003", "humidity": "3", "humidity_raw": str(hum), "temp": "25.0", "dry_time": left,
            "dry_setting": {"dry_temperature": 55, "dry_filament": "PLA"} if left else {"dry_temperature": 0}, "tray": [tray(**k)]}


def told():
    return next(p for p in Client(main.app).get("/api/ha/state").json()["printers"] if p["id"] == "p2")


fresh()
t = machine(ams={"ams": [unit(0, 16), unit(1, 41, left=200)], "tray_exist_bits": "11", "ams_exist_bits": "3"})
t.state["detail"] = "connected"
p = told()
ok("two AMS", [u["name"] for u in p["units"]] == ["AMS 1", "AMS 2"], p["units"])
ok("humidity and its limit", [(u["humidity"], u["max"]) for u in p["units"]] == [(16, 50), (41, 50)], p["units"])
ok("only the second one dries", p["units"][0]["drying"] is None and p["units"][1]["drying"]["min"] == 200, p["units"])
ok("no calibration", p["calibration"] is False)
ok("no message", p["messages"] == [], p["messages"])
settings.save({"ams_hum_max": 20})
ok("a limit of one's own", [u["max"] for u in told()["units"]] == [20, 20])

t.raw["print"].update(gcode_state="PAUSE", print_error=0x03008007)
p = told()
ok("why it paused (the texts of Bambu Lab are not there without a network)", p["messages"] == [{"level": "bad", "text": None}], p["messages"])
decode = hass.machines.hms.decode
hass.machines.hms.decode = lambda *a, **k: [{**m, "text": "The front cover fell off"} for m in decode(*a, **k)]
ok("with its text", [m["text"] for m in told()["messages"]] == ["The front cover fell off"], told()["messages"])
t.state["status"] = "offline"
p = told()
ok("printer off: neither", p["messages"] == [] and p["units"] == [], (p["messages"], p["units"]))

card = {"connected": True, "messages": [{"level": "bad", "text": "A"}, {"level": "info", "text": "B", "quiet": True}, {"level": "warn", "text": ""}]}
ok("quiet ones stay out, a code without a text says so", hass._ha_messages(card) == [{"level": "bad", "text": "A"}, {"level": "warn", "text": None}], hass._ha_messages(card))
ok("an AMS lite has no sensor", hass._ha_units([{"name": "AMS 1 · Slot 1", "ams": 1, "humidity": None, "drying": None}]) == [])
ok("nylon wants it drier", hass._ha_units([{"name": "AMS 1 · Slot 1", "ams": 1, "type": "PA-CF", "humidity": 25.4}])[0]["humidity"] == 25)
done()
