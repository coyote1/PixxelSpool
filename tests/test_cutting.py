"""The cutting and laser module of the H2 series: its jobs are no prints. They are not booked, and what the printer asks in between is
meant for the one who stands in front of it; only fire is told."""
from helper import begin, clear, done, new_spool, notes, ok, printer, prints, put_in, step, tray, unit, watcher
from filament_tool import bambu, clocks, hms

begin()
TEXTS = {"hms": {"0C00040000020017": "The visual marker was not detected during PrintThenCut; please re-paste the material to the correct position.",
                 "0300010000010001": "The heatbed temperature is abnormal; the heater may have a short circuit."},
         "err": {"0300400C": "The task was canceled.", "05008077": "The visual marker was not detected. Please ensure the paper is properly placed.",
                 "03008044": "Fire detected inside the chamber."}}
hms._texts = lambda dev, lang: TEXTS
MOUNTED = {"type": 4, "ext_tool": {"type": "CP00", "mount": 1, "mount_3d": 0}}
PRINTS = {"type": 1, "ext_tool": {"type": "", "mount": 0, "mount_3d": 0}}
U = unit(tray(0, color="FF0000FF"))
CARD = dict(subtask_id="", task_id="1364", subtask_name="Greeting_Card", total_layer_num=0, layer_num=0)
CUT = dict(gcode_file="/data/Metadata2D/c1_b1_p1.gcode", **CARD)

clear()
p, w = printer(weights={"AMS 1 · Slot 1": 10}), watcher()
asked = []
p._fetch_weights = lambda jb: asked.append(jb["name"])
step(p, w, gcode_state="FINISH", mc_percent=100, subtask_id="1", task_id="1", subtask_name="Vase", gcode_file="/data/Metadata/plate_1.gcode", total_layer_num=90,
     ams=U, device=PRINTS)
put_in("AMS 1 · Slot 1", new_spool(remain_pct=100))

# the printer puts the module on with a job of its own
step(p, w, gcode_state="RUNNING", mc_percent=10, subtask_id="0", task_id="1411", subtask_name="cutter_mount.gcode", gcode_file="cutter_mount.gcode", total_layer_num=0)
step(p, w, gcode_state="FINISH", mc_percent=100, device=MOUNTED)
ok("putting the module on is no print", not prints() and not notes(), (prints(), notes()))

# a card is cut: while it is prepared, the file is still the one of the job before
step(p, w, gcode_state="PREPARE", mc_percent=0, gcode_file="/data/Metadata/plate_1.gcode", **CARD)
ok("known from the start", bambu.job(p.snapshot())["two_d"] and not asked, asked)
step(p, w, gcode_state="PAUSE", mc_percent=0, print_error=0x05008077, **CUT)
step(p, w, gcode_state="RUNNING", mc_percent=11, print_error=0)
step(p, w, gcode_state="PAUSE", hms=[{"attr": 0x0C000400, "code": 0x00020017}, {"attr": 0x03000100, "code": 0x00010001}])
step(p, w, gcode_state="FAILED", hms=[], print_error=0x0300400C)
ok("questions, a pause and the end are not told", not notes() and not prints(), (notes(), prints()))
before = dict(clocks._jobs)
clocks.get_printers = lambda: {p.pid: p}
clocks._look_printers([])
ok("nor shown on the pixel clock", clocks._jobs[p.pid] == "idle" and clocks._print.get(p.pid) is None, clocks._jobs)
step(p, w, gcode_state="RUNNING", mc_percent=20, print_error=0x03008044)
ok("fire is told", len(notes()) == 1 and "Fire" in str(notes()), notes())
step(p, w, gcode_state="FINISH", mc_percent=100, print_error=0)

# taken off: the printer still names the job of the module, what it says now is about itself again
clear()
step(p, w, device=PRINTS, hms=[{"attr": 0x03000100, "code": 0x00010001}])
ok("module off, nothing printed yet: an error is told", bambu.job(p.snapshot())["two_d"] and "heatbed" in str(notes()), notes())
step(p, w, hms=[])
clear()
put_in("AMS 1 · Slot 1", new_spool(remain_pct=100))

# the module is off again: a print counts, and an error is told
V = dict(subtask_id="2", task_id="2", subtask_name="Cutter_Mount", gcode_file="/data/Metadata/plate_1.gcode", total_layer_num=90)
step(p, w, gcode_state="PREPARE", mc_percent=0, device=PRINTS, ams_mapping=[0], **V)
ok("a print of a cutter mount is a print", not bambu.job(p.snapshot())["two_d"])
step(p, w, gcode_state="RUNNING", mc_percent=50, hms=[{"attr": 0x03000100, "code": 0x00010001}])
ok("its error is told", len(notes()) == 1, notes())
step(p, w, gcode_state="FINISH", mc_percent=100, hms=[])
ok("and it is booked", len(prints()) == 1, prints())

# a plain G-code file of that name on a printer that has no such module (A1, P1, X1): a mount somebody designed
clear()
p, w = printer(), watcher()
step(p, w, gcode_state="FINISH", mc_percent=100, subtask_id="3", task_id="3", subtask_name="Vase", gcode_file="Vase.gcode", total_layer_num=90, ams=U)
MINE = dict(subtask_id="4", task_id="4", subtask_name="laser_mount.gcode", gcode_file="laser_mount.gcode", total_layer_num=90)
step(p, w, gcode_state="RUNNING", mc_percent=5, **MINE)
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("a print named laser_mount.gcode is a print there", len(prints()) == 1 and "Print finished" in str(notes()), (prints(), notes()))

# what a report may lack
for device in (None, {}, {"type": None}, {"type": 4}, {"type": "x", "ext_tool": []}, {"type": 1, "ext_tool": {"mount": 1}}):
    ok(f"no module: {device}", not bambu.two_d({"device": device, "gcode_file": "a.3mf"}))
ok("a print with layers stays a print", not bambu.two_d({"device": MOUNTED, "gcode_file": "/data/Metadata/plate_1.gcode", "total_layer_num": 12}))
done()
