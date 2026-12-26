"""Live 3D view of a print with skipped objects: the paths say which object they belong to, and the app knows from which layer on
an object is missing, also after a restart."""
import json
import struct
from helper import begin, clear, done, ok, print_file, printer, prints, step, tray, unit, watcher
from filament_tool import archive, bambu, db, stats, toolpath
from filament_tool.api import machines, prints as history


def part(i, *body):
    return f"; start printing object, unique label id: {i}\nM624 AQAAAAAAAAA=\n" + "\n".join(body) + f"\n; stop printing object, unique label id: {i}\nM625\n"


def preview(gcode, detail="std"):
    """[(object, feature)] of every path, layer by layer, and the head."""
    f = archive.path(archive.keep(print_file(files={"Metadata/plate_1.gcode": "M83\n" + gcode}).getvalue(), "x.gcode.3mf"))
    head, data = toolpath.build(f, 1, detail)
    hd = json.loads(head[4:])
    rows = [((hd["objects"][r[5] - 1] if r[5] else None), hd["features"][r[9]]) for r in struct.iter_unpack("<6H4B", bytes(data))]
    return [rows[a:b] for a, b in zip([0] + hd["layers"], hd["layers"])], hd


line = lambda x, name: f"; FEATURE: {name}\nG1 X{x} Y10\nG1 X{x + 9} Y10 E1"
LAYER = ("; CHANGE_LAYER\n" + part(9, line(10, "Support"), line(10, "Outer wall"), "; FEATURE: Prime tower\nG1 X80 Y80\nG1 X90 Y80 E1")
         + "; FEATURE: Prime tower\nG1 X80 Y90\nG1 X90 Y90 E1\n" + part(8, line(19, "Outer wall")))
layers, hd = preview(LAYER * 2)
want = [(9, "Support"), (9, "Outer wall"), (None, "Prime tower"), (None, "Prime tower"), (8, "Outer wall")]
ok("every path knows its object, the prime tower has none", layers == [want, want] and hd["objects"] == [9, 8], (layers, hd["objects"]))
one = "; FEATURE: Outer wall\nG1 X10 Y10\n" + part(9, "G1 X20 Y10 E1") + part(8, "G1 X30 Y10 E1")
ok("two objects side by side do not become one path", preview("; CHANGE_LAYER\n" + one)[0] == [[(9, "Outer wall"), (8, "Outer wall")]])
layers, hd = preview("".join("; CHANGE_LAYER\n" + part(i, line(10, "Outer wall")) for i in (8, 8, 9, 9)))
ok("one after the other", [x[0][0] for x in layers] == [8, 8, 9, 9], layers)
ok("a file without marks", preview("; CHANGE_LAYER\n" + line(10, "Outer wall"))[0] == [[(None, "Outer wall")]])

begin()
JOB = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", plate_idx=1, total_layer_num=20, ams=unit(tray(0)))


def runs(p, w, layer, gone=None, state="RUNNING", **k):
    step(p, w, gcode_state=state, layer_num=layer, mc_percent=layer * 5, **({} if gone is None else {"s_obj": gone}), **{**JOB, **k})
    return w.cut(p.pid)


clear()
p, w = printer(), watcher()
runs(p, w, 0, [9], "PREPARE")
ok("what the print before had skipped does not count", w.cut(p.pid) == {})
ok("nothing skipped", runs(p, w, 2, []) == {})
ok("skipped at layer 4", runs(p, w, 4, [9]) == {"9": 4})
ok("the layer stays", runs(p, w, 6) == {"9": 4})
ok("a second one", runs(p, w, 7, [9, 8], "PAUSE") == {"9": 4, "8": 7})
before = w.cut(p.pid)

p, w = printer(), watcher()         # the app starts again
ok("after a restart", runs(p, w, 9, [9, 8]) == before, w.cut(p.pid))
sha = archive.keep(print_file(files={"Metadata/plate_1.gcode": "M83\n" + LAYER}).getvalue(), "x.gcode.3mf")
p.archived = {"sha": sha, "plate": 1, "task": bambu.job(p.snapshot())["task"]}
card = machines._printer_card(p.pid, p)
ok("the card tells the 3D view", card["live3d"]["cut"] == before, card.get("live3d"))
seen = []
changed, p.on_change = p.on_change, lambda *a: seen.append(a)
with p._lock:
    p.raw["print"]["s_obj"] = [9, 8, 7]
p._changed()
ok("a skipped object alone is news", len(seen) == 1, seen)
p.on_change = changed

# the history says which ones they were
named = archive.path(archive.keep(print_file(plate_extra='<object identify_id="9" name="Lid" skipped="false"/><object identify_id="8" name="Box" skipped="false"/>'
                                             '<object identify_id="5" name="Foot" skipped="false"/>', files={"Metadata/pick_1.png": b"picture"}).getvalue(), "y.gcode.3mf"))
p.archived["sha"] = named.stem
runs(p, w, 9, [9, 8, 7])
runs(p, w, 20, state="FINISH")
r = prints()[0]
ok("recorded with the print", (r["skipped"], json.loads(r["cut"])) == (3, before | {"7": 9}), dict(r))
with db.session() as c:
    seen = stats.history(c)["prints"][0]
got = history.print_skipped(r["id"])
ok("their names", seen["cut"] == [7, 8, 9] and got == {"cut": [8, 9], "names": ["Box", "Lid"], "pick": True}, (seen["cut"], got))
ok("the plate to show them on", history.print_skipped_pick(r["id"]).body == b"picture")
named.unlink()
ok("the file is gone: nothing to tell", history.print_skipped(r["id"]) == {"cut": [], "names": [], "pick": False} and history.print_skipped_pick(r["id"]).status_code == 404)
with db.session(write=True) as c:
    c.execute("UPDATE prints SET cut = NULL")
    ok("a print from before this was noted", stats.history(c)["prints"][0]["cut"] == [] and history.print_skipped(r["id"])["names"] == [])
ok("the same file again starts whole", runs(p, w, 0, [], "PREPARE") == {} and runs(p, w, 1) == {})
for layer, gone, st in ((0, [9], "PREPARE"), (3, [], "RUNNING"), (20, [], "FINISH")):
    runs(p, w, layer, gone, st, subtask_id="78", subtask_name="z")
ok("... and is not said to have skipped what the one before had", not next(x for x in prints() if x["name"] == "z")["skipped"], [dict(x) for x in prints()])
done()
