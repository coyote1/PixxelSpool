"""A file with several plates, and the printer does not say which one it prints (A1). PixxelSpool knows it from the start and still knows it
when it begins anew in the middle of the print, after an update or a power cut: not the grams of the first plate."""
import io
import types
import zipfile
from helper import begin, clear, done, new_spool, ok, prints, put_in, spool, step, tray, unit, used, watcher
from filament_tool import bambu, db, live, printerfiles
from filament_tool.api import machines

begin()
ID, FILE = dict(subtask_id="0", task_id="0"), "x.gcode.3mf"
AMS = unit(tray(0), tray(1), {"id": "2"}, {"id": "3"}, bits="3")
GRAMS, MINUTES = {1: 100, 2: 30, 3: 50}, {1: 200, 2: 100, 3: 50}


def file(plates=(1, 2, 3), minutes=MINUTES):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("Metadata/slice_info.config", "<config>" + "".join(
            f'<plate><metadata key="index" value="{n}"/><metadata key="prediction" value="{minutes[n] * 60}"/>'
            f'<filament id="1" type="PLA" color="#FF0000" used_g="{GRAMS[n]}"/></plate>' for n in plates) + "</config>")
    f.seek(0)
    f.path = "/" + FILE
    return f


now = {}
printerfiles.download_print_file = lambda *a, **k: file(**now)
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "code": "12345678", "on": True}
class Once:     # the file is read at once, not beside it
    def __init__(self, target, args=(), **_): self.start = lambda: target(*args)
real = bambu.threading
bambu.threading = types.SimpleNamespace(**{k: getattr(real, k) for k in ("Event", "Lock", "RLock")}, Thread=Once)


def app():
    p = bambu.BambuThread("t1", machines._bambu_changed)
    p._serial, p.state, p.fresh = "", {"status": "connected"}, True
    live.printers.clear()
    live.printers["t1"] = p
    return p, watcher()


def begun(sent=2, left=100, name="x"):
    clear()
    p, w = app()
    a = new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=AMS)
    put_in("AMS 1 · Slot 1", a)
    if sent:
        p._sent = (name, sent, bambu.time.time(), p.print_no)
    p._map_at = bambu.time.time()
    step(p, w, gcode_state="PREPARE", mc_percent=0, mc_remaining_time=left, ams_mapping=[0], subtask_name=name, gcode_file=FILE, **ID)
    step(p, w, gcode_state="RUNNING", mc_percent=1, mc_remaining_time=left, layer_num=1, total_layer_num=100)
    step(p, w, mc_percent=40, mc_remaining_time=left * .6, layer_num=40)
    return p, w, a


def go_on(p, w, name="x", **k):
    step(p, w, ams=AMS, mc_percent=40, mc_remaining_time=60, layer_num=40, total_layer_num=100, gcode_file=FILE,
         **{"gcode_state": "RUNNING", "subtask_name": name, **ID, **k})


def end(name, p, w, a, grams):
    step(p, w, gcode_state="RUNNING", mc_percent=60, print_error=0)
    step(p, w, gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
    got = prints()
    ok(f"{name}: {grams} g", [used(x) for x in got] == [[(a, grams)]] and spool(a)["remain_pct"] == 100 - grams / 10, (got, spool(a)))


p, w, a = begun()
end("no restart", p, w, a, 30)
for name, k in (("restart", {}), ("restart and power cut", dict(gcode_state="PAUSE", print_error=50364423, subtask_name=FILE))):
    p, w, a = begun()
    for _ in range(2):      # twice in one print
        p, w = app()
        go_on(p, w, **k)
    end(name, p, w, a, 30)
p, w, a = begun(sent=0, left=50)
p, w = app()
go_on(p, w)
end("started at the printer, plate 3 told by its time, restart", p, w, a, 50)

clear()
p, w = app()
a = new_spool(remain_pct=100)
step(p, w, gcode_state="IDLE", ams=AMS)
put_in("AMS 1 · Slot 1", a)
p._map_at = bambu.time.time()
step(p, w, gcode_state="PREPARE", mc_percent=0, mc_remaining_time=0, plate_idx=2, ams_mapping=[0], subtask_name="x", gcode_file=FILE, **ID)
p, w = app()
go_on(p, w)
end("started elsewhere, the plate said at the start, restart while it heats up", p, w, a, 30)

# only that print
p, w, a = begun()
p, w = app()
go_on(p, w)
step(p, w, gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
bambu.time.sleep(1.1)       # two prints without an id are told apart by the second they began
p._map_at = bambu.time.time()
step(p, w, gcode_state="PREPARE", mc_percent=0, mc_remaining_time=200, layer_num=0, ams_mapping=[0])
step(p, w, gcode_state="RUNNING", mc_percent=1, mc_remaining_time=200)
step(p, w, gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
ok("the same file again, plate 1 this time", [used(x) for x in prints()] == [[(a, 30)], [(a, 100)]], [used(x) for x in prints()])
for name, k in (("another file", dict(name="y")), ("the same file from its start", dict(mc_percent=2))):
    p, w, a = begun()
    p, w = app()
    step(p, w, **{"ams": AMS, "gcode_state": "RUNNING", "mc_percent": 41, "subtask_name": k.pop("name", "x"), **ID, **k})
    ok(f"{name}: the plate is not taken over", p._sent is None, p._sent)

# a guess stays one: nobody can tell plate 1 from plate 2 here, so no objects are offered to skip (skipparts)
now["minutes"] = {1: 100, 2: 100, 3: 100}
p, w, a = begun(sent=0)
ok("a guess is not stored", p.plate_now() == 0 and p.state["weights"] == {"AMS 1 · Slot 1": 100}, (p.plate_now(), p.state["weights"]))
with db.session() as c:
    ok("... as such", c.execute("SELECT plate FROM seats").fetchone()[0] == 0)
done()
