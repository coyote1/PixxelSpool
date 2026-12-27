"""Planned prints: the filament is dried in the AMS before, so that it is done in time."""
import time
from helper import Queue, done, ok, refused
from filament_tool import bambu, planned
from filament_tool.api import queue

rig = Queue()

entry, due, look, told = rig.entry, rig.due, rig.look, rig.told

HOUR = 3600


def fresh(hours=8, ahead=12 * HOUR):
    rig.reset()
    return rig.plan(ahead=ahead, dry=hours)


def at(q, seconds):
    due(q, -seconds)


def drying(q):
    return entry(q)["dry"]


q = fresh()
v = queue.queue_drying(q, "p2")
ok("preview", v["can"] and v["units"] == [{"ams": 0, "name": "AMS 1", "temp": 45, "hours": 12, "filament": "PLA"}], v)
e = entry(q)
ok("begins so that it is done ten minutes before", abs(e["dry"]["from"] - (time.time() + 4 * HOUR - 600)) < 5
   and e["dry"]["hours"] == 8 and "dry_st" not in e, e.get("dry"))
look()
ok("not yet", not told)
at(q, 8 * HOUR + 590)
look()
ok("dries", told == [("dry", {"ams": 0, "temp": 45, "filament": "PLA", "hours": 8})], told)
ok("it shows", drying(q)["on"] and drying(q)["min"] == 480, drying(q))
look()
ok("told once", len(told) == 1)
rig.ams["dry_time"] = 0
rig.sql("UPDATE queue SET dry_st=json_set(dry_st,'$.at',1)")
ok("over", drying(q)["on"] is False)
due(q)
look()
ok("the print starts", len(rig.sent) == 1 and len(told) == 1, rig.last())
q = fresh(12, 5 * HOUR)
look()
ok("shorter when planned late", told and told[0][1]["hours"] == 4, told)
due(q)
look()
ok("still drying: stopped, waits", told[-1][0] == "dry_stop" and not rig.sent and entry(q)["start_at"], told)
look()
ok("then starts", len(rig.sent) == 1)
q = fresh(4, 5 * HOUR)
at(q, 4 * HOUR + 500)
look()
rig.stuck = True
due(q)
look()
look()
ok("told once to stop", [c[0] for c in told] == ["dry", "dry_stop"], told)
due(q, 700)
look()
ok("it never ends: says so", not rig.sent and rig.last()[1][1] == planned.DRYING, rig.last())
q = fresh(4)
rig.report["gcode_state"] = "RUNNING"
at(q, 4 * HOUR + 500)
look()
ok("busy: waits", not told and drying(q).get("from"))
at(q, HOUR / 2)
look()
ok("no time left", not told and drying(q).get("no") == "The printer is still printing"
   and rig.last()[0].startswith("No drying before"), (drying(q), rig.last()))
q = fresh(4)
rig.refuse = True
at(q, 4 * HOUR + 500)
look()
ok("the printer refuses", drying(q).get("no") and "None" not in drying(q)["no"], drying(q))
rig.refuse = False
due(q)
look()
ok("the print starts all the same", len(rig.sent) == 1)
q = fresh(4)
rig.ams["dry_time"] = 100
at(q, 4 * HOUR + 500)
look()
ok("dries already: taken over", not told and drying(q)["on"] and drying(q)["min"] == 100, drying(q))
q = fresh(4)
keep = rig.ams.pop("dry_setting")
ok("an AMS that cannot dry", queue.queue_drying(q, "p2")["can"] is False)
at(q, 4 * HOUR + 500)
look()
ok("... says so", drying(q).get("no") == "This AMS cannot dry", drying(q))
rig.ams["dry_setting"] = keep
q = fresh(4)
rig.ams["tray"][0]["tray_color"] = "FF0000FF"
v = queue.queue_drying(q, "p2")
ok("the filament is not in yet", v["can"] and not v["units"] and v["why"] == planned.NO_MATCH, v)
at(q, 4 * HOUR + 500)
look()
ok("waits for it", not told)
rig.ams["tray"][0]["tray_color"] = "00AE42FF"
look()
ok("then dries", len(told) == 1)
q = fresh(4)
at(q, 4 * HOUR + 500)
rig.online(False)
look()
rig.online()
look()
ok("out of reach: later", len(told) == 1, told)
q = fresh(None)
at(q, HOUR)
look()
ok("without drying", not told and "dry" not in entry(q))
for hours in (0, 25, True, "8", 7.5):
    ok(f"refused: {hours!r} hours", refused(rig.plan, q, dry=hours))
rig.plan(q, dry=4)
rig.change(q, start_at=None)
ok("the time removed: no drying either", rig.sql("SELECT dry_h,dry_st FROM queue") == [(None, None)])

# different filaments in one AMS: at what everything in it stands
MIXED = {"fun2": "20", "ams": {"ams": [{"id": "0", "dry_setting": {}, "tray": []}, {"id": "128", "dry_setting": {}, "tray": []}]}}
plan = lambda unit, *materials: bambu.dry_plan(MIXED, unit, list(materials))
for unit, materials, want in ((0, ("ABS", "PLA"), 45), (128, ("ABS", "PETG"), 65), (128, ("ABS",), 80), (0, ("PETG", ""), 45)):
    ok(f"together: {materials}", plan(unit, *materials)["temp"] == want, plan(unit, *materials))
ok("dried as the weakest one", plan(0, "ABS", "PLA")["filament"] == "PLA")
ok("PA takes longer", plan(128, "PA")["hours"] == 12)
for (material, ht, temp, minutes), want in ((("PLA", 0, 45, 480), 1), (("PLA", 0, 45, 470), 0), (("PLA", 0, 39, 900), 0),
                                            (("PETG", 0, 65, 480), 1), (("PETG", 0, 45, 720), 0), (("ABS", 1, 80, 320), 1),
                                            (("ABS", 1, 65, 480), 1), (("ABS", 1, 65, 400), 0), (("PLA", 0, None, 900), 0),
                                            (("", 0, 45, 320), 1)):
    ok(f"counts as dried: {material} {temp} °C {minutes} min", bambu.dried(material, bool(ht), temp, minutes) == bool(want))

done()
