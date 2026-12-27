"""Switched off in the middle of a print, the A1 calls it by its file afterwards ("x.gcode.3mf" that was "x"): what the user or PixxelSpool
knows of the print by its name is still found."""
import time
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, report, step, tray, unit, watcher
from filament_tool import bambu, db, jobnames, stats
from filament_tool.api import machines

begin()
ID = dict(subtask_id="0", task_id="0")
AMS = unit(tray(0), tray(1), {"id": "2"}, {"id": "3"}, bits="3")
FILE = "x.gcode.3mf"
PNG = b"\x89PNG\r\n\x1a\n1"

clear()
p, w = printer(weights={"AMS 1 · Slot 1": 50}), watcher()
step(p, w, gcode_state="IDLE", ams=AMS)
put_in("AMS 1 · Slot 1", new_spool(remain_pct=100))
p._map_at = time.time()
step(p, w, gcode_state="PREPARE", mc_percent=0, ams_mapping=[0, -1], subtask_name="x", gcode_file=FILE, **ID)
p._sent = ("x", 2, time.time(), p.print_no)
step(p, w, gcode_state="RUNNING", mc_percent=60, mc_remaining_time=30, layer_num=3, total_layer_num=27)
jobnames.put("x", "Granny's box", "Christmas")
stats.save_thumb("local::x", "x", PNG)
step(p, w, gcode_state="PAUSE", print_error=50364423, subtask_name=FILE, **ID)
card = machines._printer_card("t1", p)
ok("the card has the name and the project the user gave it", (card["name"], card["project"]) == ("Granny's box", "Christmas"), (card["name"], card["project"]))
ok("the plate PixxelSpool started is still known", p._sent_plate(bambu.job(p.snapshot())) == 2)
step(p, w, gcode_state="RUNNING", print_error=0)
step(p, w, gcode_state="FINISH", mc_percent=100)
got = prints()
ok("booked under them", [(x["name"], x["project"]) for x in got] == [("Granny's box", "Christmas")], got)
ok("with its picture", bool(stats.thumb_file(got[0])))

# renamed after the power cut: the next print of the file has that name, too, and no old one is left over
jobnames.put(FILE, "Box", "")
ok("renamed under the other name", (jobnames.shown("x"), jobnames.shown(FILE), jobnames.shown("x.3mf")) == ("Box", "Box", "Box") and len(jobnames._load()) == 1, jobnames._load())
jobnames.put("x", "", "")
ok("back to the file name", (jobnames.shown("x"), jobnames.shown(FILE), jobnames._load()) == ("x", "x", {}), jobnames._load())
jobnames.put("x", "Box")
ok("other files are not meant", [jobnames.get(n) for n in ("x2", "x.gcode", "y.gcode.3mf", "", None)] == [{}] * 5)

# its file cannot be read (FTP): the amounts of an earlier print of it are found under both names
with db.session(write=True) as c:
    c.execute("DELETE FROM prints")
    c.execute("INSERT INTO prints (task, name, file, state, grams, minutes, printer, detail) VALUES ('1|d', 'x', ?, 'finish', 50, 60, ?, ?)",
              (FILE, bambu.name_of("t1"), '[{"slot": "AMS 1 · Slot 1", "grams": 50}]'))
for name, want in (("x", {"AMS 1 · Slot 1": 50}), (FILE, {"AMS 1 · Slot 1": 50}), ("x2", {})):
    report(p, gcode_state="IDLE")
    p.total_min = 60
    p._earlier({"name": name, "task": "local::x", "remaining_min": None, "progress": 5, "slots": []})
    ok(f"amounts of an earlier print for {name}", p.state["weights"] == want, p.state["weights"])
done()
