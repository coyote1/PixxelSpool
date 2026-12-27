"""A print from an external holder of a printer with two nozzles: the command (and the printer, which repeats it) names the
holder only in ams_mapping2. It was booked on no spool at all, and the right holder counted as in use while nothing was loaded."""
import types
from helper import begin, clear, done, new_spool, ok, print_file, prints, put_in, step, time, tray, used, watcher
from filament_tool import archive, bambu, live, printerfiles
from filament_tool.api import control, machines, printfiles, signin

begin(archive=True)
signin.adv_why = lambda: ""
SERIAL = next(k for k, v in bambu.MODELS.items() if v == "H2D") + "TEST"
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": SERIAL, "code": "12345678", "on": True}
printerfiles.upload_print_file = lambda *a, **k: "/x.gcode.3mf"
NONE, LEFT, RIGHT = 65535, 65024, 65280


class Once:     # the file is read at once, not beside it
    def __init__(self, target, args=(), **_): self.start = lambda: target(*args)


real = bambu.threading
bambu.threading = types.SimpleNamespace(**{k: getattr(real, k) for k in ("Event", "Lock", "RLock")}, Thread=Once)
nozzles = lambda right, left, cur=0: {"nozzle": {"info": [{"id": i, "diameter": 0.4, "type": "HS01"} for i in (0, 1)]},
                                      "extruder": {"info": [{"id": 0, "snow": right}, {"id": 1, "snow": left}], "state": 2 | cur << 4}}


def run(slots, *loaded, fils=((1, "PLA", "000000", 20),), says=None):
    """Sent by PixxelSpool, printed to its end: {slot: grams booked}. says: what the printer adds to its answer"""
    clear()
    control.start_pending.clear()
    f = print_file(fils, files={"Metadata/plate_1.gcode": "G1 X1"}).getvalue()
    printerfiles.download_sent = lambda *a, **k: __import__("io").BytesIO(f)
    p = bambu.BambuThread("t1", machines._bambu_changed)
    p._serial, p.state, p.fresh, sent = SERIAL, {"status": "connected"}, True, []
    p.request = lambda m, w=4: sent.append(m["print"]) or {"ok": True, "reason": ""}
    live.printers.clear()
    live.printers["t1"] = p
    w, ids = watcher(), {}
    ams = {"ams": [{"id": "0", "info": "1003", "tray": [tray(0, color="FF0000FF")]}], "tray_exist_bits": "1", "ams_exist_bits": "1", "tray_now": "255"}
    step(p, w, gcode_state="IDLE", ams=ams, vir_slot=[tray(254, color="000000FF"), tray(255, color="000000FF")], device=nozzles(NONE, NONE))
    for name in ("External spool", "External spool 2", "AMS 1 · Slot 1"):
        ids[new_spool(remain_pct=100)] = name
        put_in(name, list(ids)[-1])
    ok("nothing loaded: no holder in use", not any(t["active"] for t in bambu.trays(p.raw)))
    printfiles.send_print(archive.keep(f, "x.gcode.3mf"), {"printer": "t1", "plate": 1, "slots": slots})
    with p._lock:
        bambu.merge(p.raw, bambu.state_in({"print": {**sent[-1], "result": "success", **(says or {})}}))
    p._map_at = time.time()
    step(p, w, gcode_state="PREPARE", mc_percent=0, mc_remaining_time=60, subtask_name="x", subtask_id="7")
    step(p, w, gcode_state="RUNNING", mc_percent=1, mc_remaining_time=60, device=nozzles(*loaded))
    step(p, w, mc_percent=50)
    now = [t["name"] for t in bambu.trays(p.raw) if t["active"]]
    p._wtry = p._wtry[:2] + (0.0,)      # its file is read once more, if it has to be
    step(p, w, mc_percent=60)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    return {ids[i]: g for x in prints() for i, g in used(x)}, now


got = run({"1": 254}, NONE, LEFT, 1)
ok("from the left holder", got == ({"External spool": 20}, ["External spool"]), got)
got = run({"1": 255}, RIGHT, NONE)
ok("from the right holder", got == ({"External spool 2": 20}, ["External spool 2"]), got)
got = run({"1": 254, "2": 0}, 0, LEFT, 1, fils=((1, "PLA", "000000", 20), (2, "PLA", "FF0000", 5)))
ok("from a holder and the AMS", got[0] == {"External spool": 20, "AMS 1 · Slot 1": 5}, got)
got = run({"1": 254}, NONE, LEFT, 1, says={"ams_mapping2": None})
ok("the answer does not name the holder: the one in use", got[0] == {"External spool": 20}, got)
got = run({"1": 0}, 0, NONE, fils=((1, "PLA", "FF0000", 5),))
ok("from the AMS", got == ({"AMS 1 · Slot 1": 5}, ["AMS 1 · Slot 1"]), got)
two = lambda m, m2: bambu.state_in({"print": {"command": "project_file", "result": "success", "ams_mapping": m, "ams_mapping2": m2}})["print"]["ams_mapping"]
ok("a filament that is not printed stays without a slot", two([-1, 3], [{"ams_id": 255, "slot_id": 255}, {"ams_id": 0, "slot_id": 3}]) == [-1, 3])
ok("an odd answer", two([-1], [None, 7]) == [-1] and two([-1], []) == [-1] and two([254], "x") == [254])
done()
