"""Two nozzles with the same filament at both: a spool runs out and the AMS goes on with the next one at that nozzle. The rest of
the print is booked on it, not on the spool that sat in the other nozzle all the time."""
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, step, tray, used, watcher

begin()
NONE = 65535


def nozzles(right, left, cur) -> dict:
    return {"extruder": {"info": [{"id": 0, "snow": right}, {"id": 1, "snow": left}], "state": 2 | cur << 4}}


def run(side, *later):
    """AMS 1 at the left nozzle, AMS 2 at the right one, the same black PLA in both. The first slot of one side (0 right, 1 left)
    runs out at half of the print: what is booked on (its spool, the next one there, the other nozzle's)."""
    clear()
    mine, other = (0, 1) if side else (1, 0)
    name = lambda u, s: f"AMS {u + 1} · Slot {s + 1}"
    both = lambda x, y=mine << 8: (y, x) if side else (x, y)
    p, w = printer(weights={name(mine, 0): 200}), watcher()
    ids = [new_spool(remain_pct=100) for _ in range(3)]
    ams = {"ams": [{"id": str(u), "info": f"1{1 - u}03", "tray": [tray(0, color="000000FF"), tray(1, color="000000FF")]} for u in (0, 1)],
           "tray_exist_bits": "33", "ams_exist_bits": "3", "tray_now": "0"}
    rest = other << 8
    at = lambda slot: nozzles(*both(NONE if slot is None else mine << 8 | slot, rest), side)
    step(p, w, gcode_state="IDLE", ams=ams, device=at(0))
    for i, slot in zip(ids, (name(mine, 0), name(mine, 1), name(other, 0))):
        put_in(slot, i)
    out = [{"attr": 0x07002000 | mine << 16, "code": 0x00030002}]
    step(p, w, gcode_state="PREPARE", mc_percent=0, subtask_id="5", subtask_name="x", mapping=[mine << 8])
    step(p, w, gcode_state="RUNNING", mc_percent=40)
    step(p, w, mc_percent=50, hms=out, device=at(None))      # the other nozzle still holds the same filament
    step(p, w, mc_percent=55, device=at(1))
    step(p, w, mc_percent=60, hms=[])
    step(p, w, gcode_state="FINISH", mc_percent=100)
    got = dict(used(prints()[0]))
    return [got.get(i) for i in ids]


ok("at the right nozzle", run(0) == [100, 100, None], run(0))
ok("at the left nozzle", run(1) == [100, 100, None], run(1))
done()
