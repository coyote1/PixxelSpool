"""The printer says from which slots a print comes a moment after its start: until then those of the print before stand there."""
import time
from helper import begin, done, ok, report, tray, unit
from filament_tool import bambu, live, printerfiles
from filament_tool.api import machines

begin()
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "code": "12345678", "on": True}
S = ["", "AMS 1 · Slot 1", "AMS 1 · Slot 2"]
AMS = unit(tray(0), tray(1), {"id": "2"}, {"id": "3"}, bits="3")
asked = []


def read(cfg, n, plate, mapping, info=None, **k):
    asked.append(list(mapping))
    info["minutes"] = 60
    return {bambu._map_name(int(mapping[0])): 50}


printerfiles.job_weights = read


def go(name, ids, first, slots, want, at="PREPARE"):
    asked.clear()
    p = bambu.BambuThread("t1", machines._bambu_changed)
    p._serial, p.state, p.fresh = "", {"status": "connected"}, True
    live.printers.clear()
    live.printers["t1"] = p
    n = lambda i: dict(subtask_id=ids[i], task_id=ids[i], subtask_name="x", gcode_file="x.3mf", plate_idx=1)
    report(p, gcode_state="IDLE", ams=AMS)
    report(p, gcode_state="PREPARE", mc_percent=0, mc_remaining_time=60, mapping=[first], **n(0))
    report(p, gcode_state="RUNNING", mc_percent=50, mc_remaining_time=30)
    report(p, gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
    ok(name + ": the first one", p.state["weights"] == {S[first + 1]: 50}, p.state["weights"])
    asked.clear()
    report(p, gcode_state="PREPARE", mc_percent=0, mc_remaining_time=60, **n(1))
    if at == "RUNNING":
        report(p, gcode_state="RUNNING")
    report(p, mapping=slots)
    report(p, gcode_state="RUNNING")
    for i in range(5):
        report(p, mc_percent=1 + i)
        time.sleep(.02)
    ok(name + ": the second one from its own slot", p.state["weights"] == {want: 50} and len(asked) <= 3, (p.state["weights"], asked))
    asked.clear()
    report(p, mc_percent=60, mapping=[first])
    report(p, mc_percent=61)
    ok(name + ": a switch in the middle of the print reads nothing again", p.state["weights"] == {want: 50} and not asked, (p.state["weights"], asked))


go("cloud", ("77", "78"), 0, [1], S[2])
go("LAN, the same file", ("0", "0"), 0, [1], S[2])
go("said once it runs", ("77", "78"), 0, [1], S[2], "RUNNING")
go("the same slot again", ("77", "78"), 1, [1], S[2])


def away(name, minutes, want, job="x", again=False, end="FINISH"):
    """The A1 says the slots only once, when it is given the print. Then it is out of reach, seen again after so many minutes."""
    p = bambu.BambuThread("t1", machines._bambu_changed)
    p._serial, p.state, p.fresh = "", {"status": "connected"}, True
    live.printers.clear()
    live.printers["t1"] = p
    report(p, gcode_state="FINISH", mc_percent=100, subtask_name=job, subtask_id="0", task_id="0", ams=AMS)

    def request(payload, wait):
        p._map_at = time.time()
        report(p, ams_mapping=payload["print"]["ams_mapping"])
        return {"ok": True, "reason": "", "data": None}
    p.request = request
    p.start_print("/x.gcode.3mf", "x", 1, [1], [{"ams_id": 0, "slot_id": 1}])
    if again:       # it was seen printing and is over, now the same file is started on its screen
        report(p, gcode_state="RUNNING", mc_percent=20, mc_remaining_time=5)
        report(p, gcode_state=end, mc_percent=100 if end == "FINISH" else 20)
    p._map_at -= minutes * 60
    p._sent = (*p._sent[:2], p._sent[2] - minutes * 60, *p._sent[3:])
    asked.clear()
    report(p, gcode_state="RUNNING", mc_percent=20, mc_remaining_time=60)
    time.sleep(.05)
    ok(name, asked == [want], asked)


away("out of reach for 10 minutes right after its start: its own slots", 10, [1])
away("an hour later the same name was started on the printer: not those slots", 60, [])
away("another print by now: not those slots", 10, [], "y")
away("a short print, then the same file again on the screen of the printer: not those slots", 10, [], again=True)
away("... also within the first minutes", 3, [], again=True)
away("... also when it had failed", 2, [], again=True, end="FAILED")
done()
