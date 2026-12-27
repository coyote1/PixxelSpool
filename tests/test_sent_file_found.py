"""The file PixxelSpool sent to the printer is the one its print is booked with, also when another file of the same name lies in the
printer's cache (from an earlier print out of the slicer). It was booked with the grams of that one."""
import ftplib
import io
import types
from helper import begin, clear, done, new_spool, ok, print_file, prints, put_in, step, tray, unit, used, watcher
from filament_tool import archive, bambu, live, printerfiles
from filament_tool import watcher as looks
from filament_tool.api import control, machines, printfiles, signin

begin(archive=True)
signin.adv_why = lambda: ""
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "code": "12345678", "on": True}
card: dict = {}
AMS = unit(tray(0), {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1")


class Card:
    """The files on the printer, with the paths as an H2C lists them."""

    def nlst(self, d):
        return [p for p in card if p.rsplit("/", 1)[0] == d.rstrip("/")]

    def size(self, p):
        return len(card[p])

    def transfercmd(self, cmd):
        got = io.BytesIO()
        path = cmd.removeprefix("STOR ")
        return types.SimpleNamespace(sendall=got.write, settimeout=lambda s: None, unwrap=lambda: None, close=lambda: card.update({path: got.getvalue()}))

    def retrbinary(self, cmd, take):
        p = cmd.removeprefix("RETR ")
        if p not in card:
            raise ftplib.error_perm("550 not there")
        take(card[p])

    voidcmd = voidresp = quit = lambda self, *a: None


printerfiles._ftp = lambda cfg: Card()


class Once:     # the file is read at once, not beside it
    def __init__(self, target, args=(), **_): self.start = lambda: target(*args)


real = bambu.threading
bambu.threading = types.SimpleNamespace(**{k: getattr(real, k) for k in ("Event", "Lock", "RLock")}, Thread=Once)
looks.threading = types.SimpleNamespace(**{k: getattr(real, k) for k in ("Event", "Lock", "RLock")}, Thread=lambda target, args=(), **_: Once(target, args))
old = print_file(((1, "PLA", "FF0000", 100),), 200, files={"Metadata/plate_1.gcode": "G1 X1"}).getvalue()
new = print_file(((1, "PLA", "FF0000", 30),), 100, files={"Metadata/plate_1.gcode": "G1 X2"}).getvalue()


def app():
    p = bambu.BambuThread("t1", machines._bambu_changed)
    p._serial, p.state, p.fresh = "", {"status": "connected"}, True
    live.printers.clear()
    live.printers["t1"] = p
    w = watcher()
    looks.LATE_WAITS = (0,)     # a print that was over already: its file is read at once
    return p, w


def run(left=100, then=None, anew=None, **files):
    """Send the new file with PixxelSpool, print it to its end: (grams booked, the archived file named by the print, path sent).
    anew: PixxelSpool begins anew in the middle of it, the printer then says this. then(p, w, job, a): something else afterwards"""
    clear()
    card.clear()
    card.update({"/" + k.replace("__", "/") + ".gcode.3mf": v for k, v in files.items()})
    control.start_pending.clear()
    p, w = app()
    said = []
    p.request = lambda m, w=4: said.append(m["print"]) or {"ok": True, "reason": ""}
    a = new_spool(remain_pct=100)
    step(p, w, gcode_state="IDLE", ams=AMS)
    put_in("AMS 1 · Slot 1", a)
    sha = archive.keep(new, "Cube.gcode.3mf")
    printfiles.send_print(sha, {"printer": "t1", "plate": 1, "slots": {"1": 0}})
    cmd = said[-1]
    job = dict(subtask_name=cmd["subtask_name"], gcode_file=cmd["file"], subtask_id="0", task_id="0")
    step(p, w, gcode_state="PREPARE", mc_percent=0, mc_remaining_time=left, ams_mapping=cmd["ams_mapping"], **job)
    step(p, w, gcode_state="RUNNING", mc_percent=1, mc_remaining_time=left, layer_num=1, total_layer_num=100)
    step(p, w, mc_percent=60, mc_remaining_time=left * .4, layer_num=60)
    for _ in range(2 if anew else 0):
        p, w = app()
        step(p, w, ams=AMS, **{"gcode_state": "RUNNING", "mc_percent": 60, "mc_remaining_time": left * .4, "layer_num": 60, "total_layer_num": 100, **job, **anew})
    step(p, w, gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
    if then:
        then(p, w, job, a)
    got = prints()
    return [g for x in got for _, g in used(x)], [x["archive"] == sha for x in got], cmd["file"]


ok("nothing else on the printer", run() == ([30], [True], "/Cube.gcode.3mf"), run())
got = run(cache__Cube=old)
ok("an older file of that name in the cache", got == ([30], [True], "/Cube.gcode.3mf"), got)
got = run(Cube=old)
ok("an older file of that name beside it: a name of its own", got[:2] == ([30], [True]) and got[2] != "/Cube.gcode.3mf", got)
got = run(Cube=old, cache__Cube=old)
ok("both", got[:2] == ([30], [True]), got)


def again(p, w, job, a):      # the one in the cache, from the slicer right afterwards
    ok("objects to skip: read from the file sent", p._sent_path({"name": "Cube"}) == "/Cube.gcode.3mf")
    bambu.time.sleep(1.1)       # two prints without an id are told apart by the second they began
    step(p, w, gcode_state="PREPARE", mc_percent=0, mc_remaining_time=200, layer_num=0, ams_mapping=[0], **job)
    step(p, w, gcode_state="RUNNING", mc_percent=1, mc_remaining_time=200)
    ok("the next print of that name is not the one sent", p._sent_path({"name": "Cube"}) == "")
    step(p, w, gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
got = run(then=again, cache__Cube=old)
ok("the older one printed from the slicer afterwards", got[:2] == ([30, 100], [True, False]), got)

# taken by the printer but never begun, then the older one is printed from the slicer. And: the print before is read late, while the new one
# is on its way
real_send = printfiles.send_print
for name, wait in (("never begun, the older one from the slicer afterwards", True), ("the print before, read when the next one is already sent", False)):
    def send(sha, how):
        p = live.printers["t1"]
        real_send(sha, how)
        if wait:
            control.start_pending["t1"]["at"] -= control.START_PENDING_S + 1
            ok("the start is given up", not control.starting("t1"))
        else:
            ok("not the file of a print that is over", p._sent_path({"name": "Cube"}) == "")
    printfiles.send_print = send
    got = run(200, cache__Cube=old)
    ok(name, got[:2] == ([100], [False]) if wait else got[:2] == ([30], [True]), got)
printfiles.send_print = real_send

for name, anew in (("PixxelSpool begins anew in the middle of it", {"mc_percent": 60}), ("... after a power cut", {"gcode_state": "PAUSE", "subtask_name": "Cube.gcode.3mf"}),
                   ("... and it is over by then", {"gcode_state": "FINISH", "mc_percent": 100, "mc_remaining_time": 0})):
    got = run(anew=anew, cache__Cube=old)
    ok(name, got[:2] == ([30], [True]), got)
got = run(then=again, anew={"mc_percent": 60}, cache__Cube=old)
ok("... and the older one printed from the slicer afterwards", got[:2] == ([30, 100], [True, False]), got)

# refused by the printer, or its file is gone from there: as for any other print
p = bambu.BambuThread("t2", lambda *a, **k: None)
p._serial = ""
p.request = lambda m, w=4: {"ok": False, "reason": "no"}
p.start_print("/Cube.gcode.3mf", "Cube", 2, [0], [])
ok("refused: the plate stays known, the file does not", p._sent_plate({"name": "Cube"}) == 2 and p._sent_path({"name": "Cube"}) == "")
ok("gone from the printer: by its name", printerfiles.download_sent({}, "Cube", "/gone.gcode.3mf").path == "/cache/Cube.gcode.3mf")
done()
