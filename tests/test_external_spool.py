"""Loading and unloading the external spool: what each printer family has to be sent."""
import threading
from helper import done, ok
from filament_tool import bambu

side = lambda i, snow: {"id": i, "snow": snow, "temp": 25}
holder = lambda i, t="", low="0", high="0": {"id": i, "tray_type": t, "nozzle_temp_min": low, "nozzle_temp_max": high}
H2 = {"cfg": "0", "fun": "0", "aux": "0", "stat": "0", "ams": {"tray_now": "0"},
      "device": {"extruder": {"info": [side(0, 65280), side(1, 65279)]}},
      "vir_slot": [holder("254"), holder("255", "PETG", "220", "260")]}
A1 = {"flag3": 1794702, "ams": {"tray_now": "254"}, "vt_tray": holder("254", "PLA", "190", "230")}
OLD = {"flag3": 0, "ams": {"tray_now": "255"}, "vt_tray": holder("254", "PLA", "190", "230")}
ONE = {"cfg": "0", "fun": "0", "aux": "0", "stat": "0", "device": {"extruder": {"info": [side(0, 65280)]}},
       "vt_tray": holder("254")}  # one nozzle, but reported like an H2


def run(report, act, **a):
    t = object.__new__(bambu.BambuThread)
    t._lock = threading.Lock()
    t.raw = {"print": report}
    t._serial = ""
    sent = []
    t.request = lambda b, *x: sent.append(b["print"]) or {"ok": True}
    try:
        t.control(act, a)
    except ValueError as e:
        return str(e)
    return sent[0]


def change(ams, target, slot, cur, tar, **k):
    return {"command": "ams_change_filament", "ams_id": ams, "target": target, "slot_id": slot, "curr_temp": cur, "tar_temp": tar,
            **k}


for name, report, want in (("H2C", H2, {"External spool 2"}), ("A1", A1, {"External spool"}), ("old firmware", OLD, set()),
                           ("one nozzle", ONE, {"External spool"})):
    ok(name + ": loaded", bambu.ext_loaded(report) == want, bambu.ext_loaded(report))
NOTHING = "No filament of the external spool is loaded"
INVALID = "Invalid request"
for name, report, act, gid, want in (("H2C", H2, "load", 254, change(254, 254, 0, -1, -1)), ("H2C", H2, "unload", 254, NOTHING),
                                     ("H2C", H2, "load", 255, change(255, 255, 0, 240, 240)),
                                     ("H2C", H2, "unload", 255, change(255, 255, 255, 240, 240)),
                                     ("A1", A1, "load", 254, change(255, 255, 0, 210, 210)),
                                     ("A1", A1, "unload", 254, change(255, 255, 255, 210, 210)), ("A1", A1, "load", 255, INVALID),
                                     ("A1", A1, "unload", 255, INVALID), ("old firmware", OLD, "load", 254,
        change(254, 254, 0, 210, 210)), ("old firmware", OLD, "unload", 254, NOTHING), ("old firmware", OLD, "load", 255, INVALID),
                                     ("old firmware", OLD, "unload", 255, INVALID),
                                     ("one nozzle", ONE, "unload", 254, change(255, 255, 255, 210, 210))):
    got = run(report, act, gid=gid)
    ok(f"{name}: {act} {gid}", got == want, got)
got = run(H2, "load", gid=254, extruder=1)
ok("H2C: into the left nozzle", got == change(254, 254, 0, -1, -1, extruder_id=1), got)
ok("H2C: there is no nozzle 7", run(H2, "load", gid=254, extruder=7) == INVALID)
got = run({**H2, "ams": {"ams": [{"id": "1", "tray": [holder("2", "PLA", "190", "230")]}]}}, "load", gid=6)
ok("from the second AMS", got == change(1, 6, 2, -1, 210), got)

done()
