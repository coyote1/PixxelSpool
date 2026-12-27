"""What is sent to start a print: slots, sides, the nozzles of an H2C and the options, compared with Bambu Studio."""
import json, threading, zipfile
from helper import DATA, done, ok
from filament_tool import bambu, startcmd


def model(path, fils, noz, extra="", layers='<layer_filament_list filament_list="1 0" layer_ranges="0 5"/>', bed="textured_plate"):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Metadata/slice_info.config",
                   f'<config><plate><metadata key="index" value="1"/>{extra}{fils}{noz}<layer_filament_lists>{layers}</layer_filament_lists></plate></config>')
        z.writestr("Metadata/plate_1.json", json.dumps({"bed_type": bed}))


f = DATA + "/t.3mf"
filament = lambda i, g, d="0.40", v="Standard", c="GFG00": f'<filament id="{i}" tray_info_idx="{c}" color="#000000" group_id="{g}" nozzle_diameter="{d}" volume_type="{v}" used_g="3"/>'
nozzle = lambda g, e: f'<nozzle id="{g}" extruder_id="{e}" nozzle_diameter="0.4" volume_type="Standard"/>'
st = {"device": {"nozzle": {"src_id": 21, "tar_id": 21, "info": [{"id": 0, "diameter": 0.4, "type": "HS01", "wear": 128.0,
                                                                  "stat": 0, "fila_id": "GFG00", "color_m": "000000FF"},
                                                                 {"id": 1, "diameter": 0.4, "type": "HS01", "wear": 0},
                                                                 {"id": 16, "diameter": 0.4, "type": "HS01", "fila_id": "GFA06",
                                                                  "color_m": "BA9594FF"},
                                                                 {"id": 17, "diameter": 0.2, "type": "HS00"}]}}}
model(f, filament(1, 1), nozzle(1, 2))
i = startcmd.plate(f, 1)
q = startcmd.question(st, i, {1: 0}, 2)["print"]
ok("bed", i["bed"] == "textured_plate")
ok("like Bambu Studio's own question", q["ams_mapping"] == [65535, 0] + [65535] * 31 and q["filament_seq"] == [-1, 0]
   and q["fila_info"] == [{"cate": "GFG00", "color": "000000FF", "direction": 2, "group": 1, "id": 1, "nozzle_d": "0.40",
                           "nozzle_v": "Standard"}] and q["calibration"] == 2 and q["extrude_cali_manual_mode"] == 0, q)
ok("mounted one under its rack place", [n["pos"] for n in q["nozzle_info"]] == [1, 16, 17, 21], q["nozzle_info"])
answer = lambda m: startcmd.answer({"mapping": m}, st, i)
ok("answer taken", answer([21] + [-1] * 31) == [21] + [-1] * 31)
ok("other rack place", answer([16]) == [16])
for m in ([1], [17], [0], [-1], [], [22], ["21"], [True], None):
    ok(f"refused {m}", answer(m) is None)
model(f, filament(1, 1) + filament(2, 2), nozzle(1, 1) + nozzle(2, 2))
i = startcmd.plate(f, 1)
q = startcmd.question(st, i, {1: 5, 2: 255}, 1)["print"]
ok("two sides, order of the layers", q["filament_seq"] == [-1, 1, 0] and q["ams_mapping"][1:3] == [1 << 8 | 1, 255 << 8], q)
ok("both sides answer", answer([1, 21]) == [1, 21] and answer([21, 1]) is None)
c = startcmd.command("H2C", "/a.3mf", "a", 1, [5, 255], [{"ams_id": 1, "slot_id": 1}, {"ams_id": 255, "slot_id": 0}], "auto",
                     "auto", False, i, [1, 21])["print"]
ok("command H2C", c["ams_mapping"] == [5, -1] and c["use_ams"] is True and c["nozzle_offset_cali"] == 2
   and c["auto_bed_leveling"] == 2 and c["bed_leveling"] is False and c["extrude_cali_flag"] == 2 and c["flow_cali"] is False
   and c["nozzle_mapping"] == [1, 21] and c["url"] == "ftp:///a.3mf", c)
model(f, filament(1, 1), nozzle(1, 1))
i = startcmd.plate(f, 1)
ok("only left: not asked", startcmd.question(st, i, {1: 0}, 2) is None)
ok("no offset with one side", startcmd.command("H2C", "/a", "a", 1, [0], [], "auto", "auto", False,
                                               i)["print"]["nozzle_offset_cali"] == 0)
model(f, filament(1, 1), nozzle(1, 2), '<metadata key="enable_filament_dynamic_map" value="true"/>')
ok("filament switcher: not asked", startcmd.question(st, startcmd.plate(f, 1), {1: 0}, 2) is None)
model(f, '<filament id="1" used_g="2"/>', "")
i = startcmd.plate(f, 1)
ok("old file", i["fils"] == [] and startcmd.question(st, i, {1: 0}, 2) is None)
ok("A1 not asked", startcmd.question({"nozzle_diameter": "0.4"}, i, {1: 0}, 2) is None)
open(DATA + "/x.3mf", "w").write("no")
ok("broken", startcmd.plate(DATA + "/x.3mf", 1)["fils"] == [])
ok("gone", startcmd.plate("/gone", 1)["bed"] == "")
ok("modes", [startcmd.mode(v, m) for v, m in (("auto", "H2C"), ("auto", "A1"), (True, "H2C"), (False, "A1"), (None, "H2C"),
                                              ("x", "A1"), ("off", "H2C"), ([], "A1"))] == ["auto", "on", "on", "off", "auto", "on",
        "off", "on"])
c = startcmd.command("A1", "/a.3mf", "a", 1, [254], [{"ams_id": 254, "slot_id": 0}], "on", "on", True, {})["print"]
ok("command A1", c["url"] == "file:///sdcard/a.3mf" and c["ams_mapping"] == [254] and c["use_ams"] is False
   and c["bed_leveling"] is True and c["flow_cali"] is True and c["auto_bed_leveling"] == 1 and "nozzle_mapping" not in c
   and c["bed_type"] == "auto" and c["timelapse"] is True)

# the whole way: asked first, then started
t = bambu.BambuThread.__new__(bambu.BambuThread)
t._lock = threading.Lock()
t.raw = {"print": st}
t._serial = "31B0"
t.pid = "p1"
t.state, t.print_no = {}, 0
sent = []


def req(p, w=4):
    sent.append(p["print"])
    return {"ok": True, "reason": "", "data": R} if p["print"]["command"] != "project_file" else {"ok": True, "reason": ""}


t.request = req
t.command = lambda p: sent.append(p)
model(f, filament(1, 1), nozzle(1, 2))
i = startcmd.plate(f, 1)
for R, want in (({"mapping": [16]}, [16]), (None, None), ({"mapping": [1]}, None)):
    sent.clear()
    t.start_print("/a.3mf", "a", 1, [0], [{"ams_id": 0, "slot_id": 0}], info=i, picked={1: 0})
    ok(f"start {R}", [x["command"] for x in sent] == ["get_auto_nozzle_mapping", "project_file"]
       and sent[1].get("nozzle_mapping") == want)

done()
