"""Printers with two nozzles: a print that starts by itself takes the AMS at the nozzle it was sliced for. And the hints about
nozzles that do not suit a filament."""
import io
import zipfile

from helper import begin, clear, done, mock_printer, new_spool, ok, printer, put_in, report, tray, unit
from filament_tool import archive, bambu, db, queries
from filament_tool.api import ams, printfiles, queue, signin

begin(archive=True)
signin.adv_why = lambda: ""
name = bambu.model_name
bambu.get, bambu.model_name = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "on": True}, lambda s: "H2D"


def file(side, word):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("Metadata/slice_info.config", '<config><plate><metadata key="index" value="1"/><metadata key="prediction" value="3600"/>'
                   f'<metadata key="weight" value="20"/><nozzle id="0" extruder_id="{side}" nozzle_diameter="0.4" volume_type="Standard"/>'
                   '<filament id="1" tray_info_idx="GFA00" type="PLA" color="#000000" used_g="20" group_id="0" nozzle_diameter="0.40" '
                   'volume_type="Standard"/></plate></config>')
        z.writestr("3D/3dmodel.model", "<model></model>")
        z.writestr("x", word)
    return archive.keep(f.getvalue(), f"{word}.gcode.3mf")


def pick(sha, left="1101", right="1001", bits="11"):
    trays = [{"id": "0", "info": left, "tray": [tray(0, color="000000FF")]}, {"id": "1", "info": right, "tray": [tray(0, color="000000FF")]}]
    t = mock_printer("h", {"print": {"gcode_state": "IDLE", "fun2": "20", "ams": {"ams": trays, "tray_exist_bits": bits, "ams_exist_bits": "3"},
                                     "device": {"nozzle": {"info": [{"id": n, "diameter": 0.4, "type": "HS01"} for n in (0, 1)]}}}})
    t.state.update(trays=bambu.ha_trays(t.raw), ams_known=True)
    return queue.pick_slots({"sha": sha, "plate": 1}, "h")[0]


left, right = file(1, "left"), file(2, "right")
ok("sliced for the left nozzle", pick(left) == {1: 0}, pick(left))
ok("sliced for the right nozzle", pick(right) == {1: 4}, pick(right))
ok("only the other nozzle has it: a person decides", pick(right, bits="1") is None, pick(right, bits="1"))
ok("the AMS feeds both nozzles", pick(right, left="1E01", right="1E01") == {1: 0}, pick(right, left="1E01", right="1E01"))

# by hand, in the window: it knows the nozzle of each slot and of the filament (offSide in printagain.js). It chose the first slot with the colour
def seen(sha, **k):
    pick(sha, **k)
    plan = printfiles.archive_plan(sha)
    return [s.get("side") for s in plan["printers"][0]["slots"]], [f.get("side") for f in plan["plates"][0]["filaments"]]


ok("window: sliced for the left nozzle", seen(left) == ([1, 2], [1]), seen(left))
ok("window: sliced for the right nozzle", seen(right) == ([1, 2], [2]), seen(right))
ok("window: the AMS feeds both", not any(seen(right, left="1E01", right="1E01")[0]), seen(right, left="1E01", right="1E01"))

# the external holders: the left one feeds the left nozzle, the right one the right nozzle. The first with the colour was taken
def hold(sha, black=("254", "255"), one=False, **dev):
    vs = [tray(i, color="000000FF" if i in black else "FFFFFFFF") for i in (("255",) if one else ("254", "255"))]
    t = mock_printer("h", {"print": {"gcode_state": "IDLE", "fun2": "20", "ams": {"ams": []}, "vir_slot": vs,
                                     "device": {"nozzle": {"info": [{"id": n, "diameter": 0.4, "type": "HS01"} for n in ((0,) if one else (0, 1))]}, **dev}}})
    t.state.update(trays=bambu.ha_trays(t.raw), ams_known=True)
    return queue.pick_slots({"sha": sha, "plate": 1}, "h")[0]


ok("both holders: the left one", hold(left) == {1: 254}, hold(left))
ok("both holders: the right one", hold(right) == {1: 255}, hold(right))
ok("only at the other nozzle: a person decides", hold(right, black=("254",)) is None and hold(left, black=("255",)) is None)
ok("with a Filament Track Switch either", hold(right, black=("254",), fila_switch={"in": [-1, -1], "out": [14, 14]}) == {1: 254})
ok("a single holder feeds the only nozzle", hold(left, one=True) == {1: 255}, hold(left, one=True))

# both nozzles hold filament all the time: the slot shown as in use (also to Home Assistant and the clock) is that of the one in use
def in_use(right_, left_, **ext):
    p = {"ams": {"tray_now": "255", "ams": [{"id": u, "tray": [{"id": "0"}]} for u in ("0", "1")]}, "vir_slot": [{"id": "254"}, {"id": "255"}],
         "device": {"extruder": {"info": [{"id": 0, "snow": right_}, {"id": 1, "snow": left_}], **ext}}}
    return [t["name"] for t in bambu.trays({"print": p}) if t["active"]]


A1, A2 = "AMS 1 · Slot 1", "AMS 2 · Slot 1"
ok("the right one prints", in_use(256, 0, state=2) == [A2], in_use(256, 0, state=2))
ok("the left one prints", in_use(256, 0, state=2 | 1 << 4) == [A1], in_use(256, 0, state=2 | 1 << 4))
ok("the left one changes its filament", in_use(256, 65535, state=2 | 1 << 4) == [], in_use(256, 65535, state=2 | 1 << 4))
ok("the left one prints from its holder", in_use(256, 65024, state=2 | 1 << 4) == ["External spool"], in_use(256, 65024, state=2 | 1 << 4))
ok("nobody says which one", in_use(256, 0) == [A1, A2], in_use(256, 0))

# the nozzle does not suit the filament
bambu.model_name = lambda s: "P1S"
lines = queries.line_info()["lines"]
hard = next(k for k, v in lines.items() if v.get("steel") == "hard" and v.get("ams") not in ("external", "external_all", "none", "ht"))
small = next(k for k, v in lines.items() if v.get("n02") == "no" and v.get("steel") not in ("hard", "norec"))
for line, size, kind, suits in ((hard, "0.4", "stainless_steel", False), (hard, "0.4", "hardened_steel", True), (small, "0.2", "hardened_steel", False)):
    clear()
    p = printer("t1")
    report(p, gcode_state="IDLE", ams=unit(tray(0)), nozzle_diameter=size, nozzle_type=kind)
    with db.session() as c:
        pid = c.execute("SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name=? LIMIT 1", (line,)).fetchone()[0]
    put_in("AMS 1 · Slot 1", new_spool(pid))
    got = ams._fit_issues("t1", ["AMS 1 · Slot 1"], {t["name"]: t for t in ams.view()})
    ok(f"{line} with {size} {kind}", bool(got) != suits, got)
done()
