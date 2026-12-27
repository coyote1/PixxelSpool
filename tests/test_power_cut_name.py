"""The A1 loses its power in the middle of a print and goes on with it: from then on it calls the print by its file
("x.gcode.3mf" that was "x"), and it does not say again from which slots it prints. Still the same print."""
import time
from helper import begin, clear, done, new_spool, ok, printer, prints, put_in, spool, step, tray, unit, used, watcher
from filament_tool import bambu, db, layernote

begin()
ID = dict(subtask_id="0", task_id="0")
AMS = unit(tray(0), tray(1), {"id": "2"}, {"id": "3"}, bits="3")
FILE = "x.gcode.3mf"


def begun():
    clear()
    p, w = printer(weights={"AMS 1 · Slot 1": 50}), watcher()
    a, b = new_spool(remain_pct=100), new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=AMS)
    put_in("AMS 1 · Slot 1", a)
    put_in("AMS 1 · Slot 2", b)
    p._map_at = time.time()
    step(p, w, gcode_state="PREPARE", mc_percent=0, ams_mapping=[0, -1], subtask_name="x", **ID)
    step(p, w, gcode_state="RUNNING", mc_percent=30, mc_remaining_time=30, layer_num=3, total_layer_num=27)
    step(p, w, mc_percent=69)
    return p, w, a, b


def on(p, w):
    """Switched on again: another slot would come out of the file now."""
    p.file_weights = {"AMS 1 · Slot 2": 50}
    step(p, w, gcode_state="PAUSE", mc_percent=70, layer_num=6, print_error=50364423, subtask_name=FILE, gcode_file=FILE, **ID)


def end(name, p, w, a, b):
    step(p, w, gcode_state="RUNNING", print_error=0)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    got = prints()
    ok(name + ": booked once, from the spool it was printed from", len(got) == 1 and used(got[0]) == [(a, 50)], got)
    ok(name + ": the other one is untouched", (spool(a)["remain_pct"], spool(b)["remain_pct"]) == (95, 100), (spool(a), spool(b)))
    step(p, w, gcode_state="IDLE")
    step(p, w, gcode_state="FINISH")
    ok(name + ": not a second time", len(prints()) == 1, prints())


p, w, a, b = begun()
no, start = p.print_no, w._job_start["t1"]
layernote.choose("t1", 20, bambu.job(p.snapshot())["task"])
p._map_at -= 600
p._heard -= 200
w._last["t1"]["at"] -= 200
on(p, w)
j = bambu.job(p.snapshot())
ok("the same print, its slots are still known", p.print_no == no and w._job_start["t1"] == start and j["mapping"] == [0, -1]
   and p.state["weights"] == {"AMS 1 · Slot 1": 50}, (p.print_no, j["mapping"], p.state["weights"]))
ok("the wish for a layer stays", layernote._same(layernote._notes["t1"], p, j))
end("switched off and on", p, w, a, b)

# PixxelSpool was off as well
p, w, a, b = begun()
p = printer(weights={})
with p._lock:
    bambu.merge(p.raw, {"print": {"ams": AMS}})
w = watcher()
step(p, w, gcode_state="PAUSE", mc_percent=70, layer_num=6, mc_remaining_time=10, total_layer_num=27, subtask_name=FILE, gcode_file=FILE, ams=AMS, **ID)
ok("... with a new start of PixxelSpool: the slots as they were stored", bambu.job(p.snapshot())["mapping"] == [0, -1], bambu.job(p.snapshot())["mapping"])
p.state.update(weights={"AMS 1 · Slot 1": 50})
end("... with a new start of PixxelSpool", p, w, a, b)

# other prints stay other prints
for old, new, want in ((("local::x", "x"), ("local::x", FILE), False), (("77", "x"), ("local::x", FILE), False),
                       (("local::x", "x"), ("local::y", "y.gcode.3mf"), True), (("77", "x"), ("78", FILE), True),
                       (("local:5:x", "x"), ("local:6:x", FILE), True)):
    ok(f"{old} and {new}", bambu._other_print(old, new) is want)
ok("only the ending goes", [bambu._bare(x) for x in ("a.3mf", "a.GCODE.3MF", "a.gcode", "a.3mf.b", ".3mf", "", None)]
   == ["a", "a", "a.gcode", "a.3mf.b", ".3mf", "", ""])

# the update to this version in the middle of such a print
with db.session(write=True) as c:
    c.execute("INSERT OR REPLACE INTO seats (printer, task, data, log, name, cut, slots) VALUES ('t9', 'local::x_1.gcode.3mf', '{}', '[]', ?, '{}', '[0]')", (FILE,))
    c.execute("INSERT INTO energy (printer, task, entity, last, used, at) VALUES ('t9', 'local::x_1.3mf', 'e', 1, 1, 1)")
    c.execute("INSERT OR REPLACE INTO seats (printer, task, data, log, name, cut, slots) VALUES ('t8', '7.gcode.3mf', '{}', '[]', ?, '{}', '[0]')", (FILE,))
    db._migrate(c)
    db._migrate(c)
    got = [r[0] for t in ("seats", "energy") for r in c.execute(f"SELECT task FROM {t} WHERE printer IN ('t8', 't9') ORDER BY printer")]
ok("stored under its new id", got == ["7.gcode.3mf", "local::x_1", "local::x_1"], got)
# every start does that again: a print is found under its id after it, whatever its file is called
for name in ("x.gcode.3mf", "x.3mf.gcode.3mf", "x.3mf.3mf", "x.gcode", ".3mf"):
    task = bambu._task_id({**ID, "subtask_name": name})
    with db.session(write=True) as c:
        c.execute("INSERT OR REPLACE INTO seats (printer, task, data, log, name, cut, slots) VALUES ('t9', ?, '{}', '[]', ?, '{}', '[0]')", (task, name))
        db._migrate(c)
        got = c.execute("SELECT task FROM seats WHERE printer = 't9'").fetchone()[0]
    ok(f"{name}: its slots are known after a restart", got == task, (got, task))
done()
