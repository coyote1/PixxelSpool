"""What differs from model to model, compared with the printer files of Bambu Studio 2.x (resources/printers): which way the axes go,
how hot the heaters may be, the camera, the AMS lite. A wrong direction drives the head into the build plate."""
import time

from helper import begin, clear, done, new_spool, ok, print_file, printer as reporter, prints, put_in, spool, step, tray, unit, used, watcher
from printer_reports import SERIAL, a1, h2c, printer
from filament_tool import bambu, camera, printerfiles, startcmd
from filament_tool.api import ams, control
from filament_tool.logic import InventoryError

begin(lan_control=True)
control.signin.adv_check = lambda: None
REQ = type("R", (), {"state": None})()
SERIAL.update({m: s + "TEST" for s, m in bambu.MODELS.items()}, **{"new": "99ZTEST"})
# model: nozzle, bed, chamber (None: not heated), "i3" or "xy", single pictures of the camera and files under /sdcard
STUDIO = {"X1 Carbon": (300, 120, None, "xy", 0), "X1": (300, 120, None, "xy", 0), "X1E": (320, 110, 60, "xy", 0), "P1P": (300, 100, None, "xy", 1),
          "P1S": (300, 100, None, "xy", 1), "P2S": (300, 110, None, "xy", 0), "P3C": (300, 110, None, "xy", 0), "A1 mini": (300, 80, None, "i3", 1),
          "A1": (300, 100, None, "i3", 1), "A2L": (300, 80, None, "i3", 1), "X2D": (300, 120, 65, "xy", 0), "H2D": (350, 120, 65, "xy", 0),
          "H2D Pro": (350, 120, 65, "xy", 0), "H2C": (350, 120, 65, "xy", 0), "H2S": (350, 120, 65, "xy", 0), "H3C": (350, 120, 65, "xy", 0)}
ok("every model is in here", set(STUDIO) == set(bambu.MODELS.values()), set(bambu.MODELS.values()) ^ set(STUDIO))


def said(call, **k) -> str:
    try:
        call({"printer": "p1", **k})
    except InventoryError as e:
        return str(e)
    return ""


ctl = lambda **k: said(lambda p: control.printer_ctl(REQ, p), **k)
move = lambda **k: said(lambda p: control.printer_move(REQ, p), **k)


def went(sent) -> list:
    """+1 or -1 of each move sent, as G-code or as the newer command"""
    p = [x["print"] for x in sent]
    return [x["dir"] if x["command"] == "xyz_ctrl" else -1 if any(f"G1 {a}-" in x["param"] for a in "XYZ") else 1 for x in p]


for m, (noz, bed, chamber, arch, jpeg) in STUDIO.items():
    raw = h2c()
    raw["device"]["ctc"] = {"info": {"temp": 30}}      # also those without a heater there may name the temperature
    t, sent = printer(m, raw)
    top = {h["part"]: h["max"] for h in bambu.printer_view(t.snapshot(), m)["ctl"]["heat"]}
    ok(f"{m}: how hot", top == {"nozzle": noz, "bed": bed, **({"chamber": chamber} if chamber else {})}, top)
    ok(f"{m}: not hotter", all(ctl(action="temp", part=k, nozzle=0, value=v + 1) for k, v in top.items()) and not sent, sent)
    ok(f"{m}: chamber", (ctl(action="temp", part="chamber", value=40) == "") == bool(chamber) == bool(sent), sent)
    for kind, more in (("G-code", {"fun": "0"}), ("newer command", {"fun": "4000000000"})):
        t, sent = printer(m, a1(**more))
        for axis, s in (("Z", -10), ("Z", 10), ("Y", 10), ("X", 10)):
            move(axis=axis, step=s)
        ok(f"{m}: which way, {kind}", went(sent) == ([1, -1, -1, 1] if arch == "i3" else [-1, 1, 1, 1]), went(sent))
    v = bambu.printer_view(t.snapshot(), m)
    ok(f"{m}: the page knows it", v["slinger"] is (arch == "i3") and [f["id"] for f in v["ctl"]["fans"]] == ([1] if arch == "i3" else [1, 2, 3]), v["slinger"])
    ok(f"{m}: camera", camera.jpeg_camera({"serial": SERIAL[m]}) == bool(jpeg))
    url = startcmd.command(m, "/a.3mf", "a", 1, [0], [], "on", "on", False, {})["print"]["url"]
    ok(f"{m}: where its file lies", url == ("file:///sdcard/a.3mf" if jpeg else "ftp:///a.3mf"), url)

# a model that is not known yet: what every one stands, and not up or down, which could be the wrong way
t, sent = printer("new", h2c())
v = bambu.printer_view(t.snapshot(), "")
top = {h["part"]: h["max"] for h in v["ctl"]["heat"]}
ok("unknown: as careful as the most careful", top == {k: min(x[i] for x in STUDIO.values()) for i, k in enumerate(("nozzle", "bed"))}, top)
ok("unknown: not up or down", v["slinger"] is None and move(axis="Z", step=-10) == "Invalid request" and not sent, sent)
ok("unknown: the others and Home", move(axis="X", step=10) == said(control.printer_home) == "" and len(sent) == 2, sent)

# the AMS lite says 100 % whatever is left, also on the A2L; a real AMS there measures
LITE = {"id": "0", "humidity_raw": "0", "temp": "0", "tray": [tray(0, uuid="A" * 32)]}
seen = lambda u, m: [(x["remain"], x["kind"]) for x in bambu.ha_trays({"print": {"ams": {"ams": [u], "tray_exist_bits": "1"}}}, m)]
for m in ("A1", "A1 mini", "A2L"):
    ok(f"{m}: AMS lite", seen(LITE, m) == [(-1, "lite")], seen(LITE, m))
    ok(f"{m}: a real AMS", seen({**LITE, "humidity_raw": "30", "temp": "25"}, m) == [(100, "ams")])
no = lambda m, kind: [i["code"] for i in ams.line_issues({"ams": "nolite"}, [], m, "AMS 1 · Slot 1", kind)]
ok("not for the AMS lite", no("A2L", "lite") == no("A1", None) == ["lite"] and no("A1", "pro") == no("A1", "ams") == no("P1S", None) == [], no("A1", "pro"))

# a single external holder: 254 in one protocol, 255 in the other. Printed from it, it is always its spool
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "code": "12345678", "on": True}
printerfiles.download_print_file = lambda *a, **k: print_file([(1, "PLA", "FF0000", 50)])
for name, holder, number in (("254 as 255", {"vt_tray": tray(254)}, 255), ("255 as 254", {"vir_slot": [tray(255)]}, 254), ("254", {"vt_tray": tray(254)}, 254),
                             ("255 as 65024", {"vir_slot": [tray(255)]}, 65024), ("two holders", {"vir_slot": [tray(254, color="00FF00FF"), tray(255)]}, 255)):
    clear()
    p, w = reporter(), watcher()
    p._fetch_weights = lambda jb, p=p: bambu.BambuThread._fetch_weights(p, jb)
    step(p, w, gcode_state="IDLE", ams={"ams": []}, **holder)
    slot = bambu.ha_trays(p.raw)[-1]["name"]
    s = new_spool(remain_pct=100)
    put_in(slot, s)
    p._map_at = time.time()
    step(p, w, gcode_state="PREPARE", mc_percent=0, subtask_id="5", subtask_name="x", ams_mapping=[number])
    for pc in (1, 50, 99):
        step(p, w, gcode_state="RUNNING", mc_percent=pc)
    end = time.time() + 5
    while not p.state.get("weights") and time.time() < end:
        time.sleep(.02)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    ok(f"external spool {name}", used(prints()[0]) == [(s, 50)] and spool(s)["remain_pct"] == 95, prints())
done()
