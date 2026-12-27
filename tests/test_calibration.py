"""A calibration is no print: not in the statistics, no event for Home Assistant, and its time left counts down."""
import json, logging
from types import SimpleNamespace
from helper import begin, done, mock_printer, ok
from filament_tool import bambu, db, jobnames, live, push
from filament_tool.watcher import Watcher
from filament_tool.api import hass, machines

begin(lang="de", language="de")
calibrates = lambda **k: bambu.job({"print": {"gcode_state": "RUNNING", **k}})["calibration"]
ok("by file", calibrates(gcode_file="/usr/etc/print/auto_cali_for_user_param.gcode"))
ok("by name only", calibrates(subtask_name="auto_cali_for_user_param", gcode_file="x.gcode"))
ok("a print is none", not calibrates(subtask_name="Benchy", gcode_file="/data/Metadata/plate_1.gcode"))
t = mock_printer("p2")
bambu.name_of = lambda p: "A1"
bambu.get = lambda p: {"id": p, "ip": "x", "serial": "", "on": True}
got = []
handler = logging.Handler()
handler.emit = lambda r: got.append(r.getMessage())
logging.getLogger("bambu").addHandler(handler)
logging.getLogger("bambu").setLevel(logging.INFO)
REPORT = {"gcode_state": "RUNNING", "subtask_name": "auto_cali_for_user_param", "gcode_file": "", "task_id": "0", "subtask_id": "0",
          "mc_percent": 2, "mc_remaining_time": 28, "layer_num": 0, "total_layer_num": 0, "stg_cur": 13}
t.raw = {"print": dict(REPORT)}
t._changed()
t._changed()
t.raw["print"]["mc_percent"] = 3
t._changed()
lines = [x for x in got if "calibrates" in x]
ok("log only on change", len(lines) == 2 and "mc_remaining_time=28" in lines[0] and "stg_cur=13" in lines[0], lines)
card = machines._printer_card("p2", t)
ok("card", card["calibration"] and card["state_text"] == "Calibrating" and card["name"] == "Kalibrierung"
   and card["remaining_min"] == 28 and not card["layers"], {k: card.get(k)
                                                            for k in ("calibration", "state_text", "name", "remaining_min",
                                                                      "layers")})
w = Watcher(lambda: dict(live.printers), lambda p: "", lambda: None, lambda p: None, lambda: None)
bell = lambda: [r[0] + "|" + r[1] for r in db.connect().execute("SELECT title,args FROM notices")]
prints_before = db.connect().execute("SELECT COUNT(*) FROM prints").fetchone()[0]
bell_before = len(bell())
w._printer("p2", t)
t.raw["print"].update(gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
t._changed()
w._printer("p2", t)
ok("no print in the statistics, no 'print finished'",
   db.connect().execute("SELECT COUNT(*) FROM prints").fetchone()[0] == prints_before and len(bell()) == bell_before,
   bell()[bell_before:])
ok("a print afterwards", (t.raw["print"].update(gcode_state="RUNNING", subtask_name="Benchy", gcode_file="plate_1.gcode")
                          or bambu.job(t.raw)["calibration"]) is False)
ok("words", push._tr("Calibrating") == "Kalibrierung läuft" and jobnames.of_job({"calibration": False, "name": "A_B.3mf"}) == "A B")

# time left: the A1 says 28 from the first to the last minute
real = bambu.time.monotonic
off = [0]
bambu.time.monotonic = lambda: real() + off[0]


def report(**k):
    t.raw["print"].update(k)
    t._changed()
    return bambu.job(t.snapshot())["remaining_min"], t.state["job"]["remaining_min"]


CALIBRATION = dict(gcode_state="RUNNING", subtask_name="auto_cali_for_user_param", gcode_file="", mc_percent=2,
                   mc_remaining_time=28)
ok("starts", report(**CALIBRATION) == (28, 28))
off[0] = 600
ok("10 minutes later", report(mc_percent=34) == (18, 18), report())
off[0] = 1500
ok("no progress in between: still counts", report() == (3, 3))
off[0] = 1900
ok("longer than announced: 1", report(mc_percent=99) == (1, 1))
ok("the printer says something else", report(mc_remaining_time=5) == (5, 5))
ok("paused", report(gcode_state="PAUSE")[0] == 5)
off[0] = 2500
ok("stands still while paused", report()[0] == 5)
report(gcode_state="RUNNING")
off[0] = 2560
ok("goes on", report()[0] == 4, report())
ok("raw value stays for the log", t.raw["print"]["mc_remaining_time"] == 5)
ok("over", report(gcode_state="FINISH", mc_percent=100, mc_remaining_time=0) == (0, 0))
ok("a print is not touched", report(gcode_state="RUNNING", subtask_name="Benchy", mc_remaining_time=40) == (40, 40))
off[0] = 3200
ok("a print is not counted down", report() == (40, 40))
bambu.time.monotonic = real


# what Home Assistant's integration gets: it tells of a finished print when a state it knows ends with "finish"
def seen(*reports):
    out = []
    for k in reports:
        report(**k)
        p = next(p for p in json.loads(json.dumps(hass.ha_state(SimpleNamespace(headers={}, cookies={}))))["printers"]
                 if p["id"] == "p2")
        out.append((p["state"], p["job"]))
    return out


over = {"gcode_state": "FINISH", "mc_percent": 100, "mc_remaining_time": 0}
got = seen(CALIBRATION, over)
ok("Home Assistant: a calibration ends without \"finish\"", got == [("running", "Kalibrierung läuft"), ("idle", None)], got)
got = seen(CALIBRATION, {"gcode_state": "FAILED"})
ok("Home Assistant: broken off, no \"failed\"", got[-1][0] not in ("finish", "failed"), got)
got = seen({**CALIBRATION, "subtask_name": "Benchy", "subtask_id": "5"}, over)
ok("Home Assistant: a print does", got == [("running", "Benchy"), ("finish", "Benchy")], got)

done()
