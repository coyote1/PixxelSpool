"""The humidity of an AMS is shown in percent and warned about by it. The printer reports it next to a rough level (1 to 5): on a
printer that does nothing the percentage has to follow at once, not only when the level or something else changes."""
import copy

from helper import done, ok

from filament_tool import bambu

tray = {"id": "0", "tray_type": "PLA", "tray_color": "FF0000FF", "remain": 80, "tray_uuid": "A1" * 16, "tag_uid": "A1" * 8}
idle = {"gcode_state": "IDLE", "ams": {"tray_exist_bits": "1", "ams_exist_bits": "1", "tray_now": "255", "ams": [
    {"id": "0", "info": "1003", "humidity": "3", "humidity_raw": "31", "temp": "24.0", "tray": [tray]}]}}
told = []
p = bambu.MockPrinter("p1", lambda pid, ch: told.append(ch))
p.raw, p.fresh = {"print": copy.deepcopy(idle)}, True
unit = p.raw["print"]["ams"]["ams"][0]


def report(**k):
    n = len(told)
    unit.update(k)
    p._changed()
    return next(t["humidity"] for t in p.state["trays"] if t["name"].startswith("AMS")), len(told) - n


ok("first report", report()[0] == 31, p.state["trays"])
ok("the same again: nothing to tell", report() == (31, 0))
ok("the level stays, the percentage rises: shown and told", report(humidity_raw="39") == (39, 1), p.state["trays"])
ok("it falls again", report(humidity_raw="33") == (33, 1))
# between two numbers: each change would load every open page anew
n = [report(humidity_raw=str(33 + i % 2))[1] for i in range(1, 60)]
ok("jumping by one percent: not told each time", sum(n) == 0, n)
now = bambu.time.time()
bambu.time.time = lambda: now + 61
ok("... but after a minute, and a jump by more at once", report(humidity_raw="34") == (34, 1) and report(humidity_raw="33")[1] == 0 and report(humidity_raw="36") == (36, 1))
ok("only the temperature: no redraw", report(temp="24.5")[1] == 0)
ok("an AMS lite sends 0: none", report(humidity="0", humidity_raw="0", temp="0")[0] is None)
done()
