"""Flow dynamics profiles on the printer: created, changed and deleted with the exact messages, and the spools follow."""
import copy
import json
from helper import begin, done, new_spool, ok
from printer_reports import a1, h2c, printer
from filament_tool import bambu, db, kvalues
from filament_tool.api import control
from filament_tool.logic import InventoryError

begin(lan_control=True)
bambu.K_WAITS = (0, 0)
control.signin.adv_check = lambda: None
ROWS = [{"cali_idx": 3, "name": "Green", "filament_id": "GFA00", "setting_id": "GFSA00_17", "k_value": "0.024000", "n_coef": "1.400000"},
        {"cali_idx": 4, "name": "Fast", "filament_id": "GFA00", "setting_id": "GFSA00_17", "k_value": "0.031", "n_coef": "1.4", "extruder_id": 0, "nozzle_id": "HH00-0.4"},
        {"cali_idx": 5, "name": "Green", "filament_id": "GFG99", "k_value": "0.04", "n_coef": "1.4"}]


def a1_with(rows=ROWS, takes=True, raw=None):
    """An A1 that answers with its table and changes it as it is told (takes=False: it says yes and does nothing)."""
    t, _ = printer("A1", raw or a1())
    table, sent = copy.deepcopy(rows), []

    def request(payload, wait=4):
        c = payload["print"]
        if c["command"] == "extrusion_cali_get":
            return {"ok": True, "reason": "", "data": {"filaments": copy.deepcopy(table)}}
        sent.append(copy.deepcopy(payload))
        if takes and c["command"] == "extrusion_cali_set":
            for f in c["filaments"]:
                table[:] = [r for r in table if r["cali_idx"] != f.get("cali_idx")]
                table.append({"cali_idx": f.get("cali_idx", 9), **{k: f[k] for k in ("name", "filament_id", "setting_id", "k_value", "n_coef")}})
        if takes and c["command"] == "extrusion_cali_del":
            table[:] = [r for r in table if r["cali_idx"] != c["cali_idx"]]
        return {"ok": True, "reason": ""}
    t.request, t.k_table = request, lambda: bambu.BambuThread.k_table(t)
    return t, sent


def said(call, *a) -> str:
    try:
        call(*a)
    except (ValueError, InventoryError) as e:
        return str(e)
    return ""


do = lambda t, act, **k: control.printer_ctl(type("R", (), {"state": None})(), {"printer": "p1", "action": act, "entity": "bambu:0", **k})
t, sent = a1_with()
t.k_table()
do(t, "kset", name="  Blue   one ", k=0.0216)
ok("new", sent == [{"print": {"command": "extrusion_cali_set", "nozzle_diameter": "0.4", "filaments": [{
    "tray_id": -1, "extruder_id": 0, "nozzle_id": "HS00-0.4", "nozzle_diameter": "0.4", "ams_id": 0, "slot_id": 0, "filament_id": "GFA00",
    "setting_id": "GFSA00_17", "name": "Blue one", "k_value": "0.022000", "n_coef": "0.000000"}]}}], sent)
ok("the table is read again", any(r["name"] == "Blue one" for r in t.k_table()))

mine, other = new_spool(), new_spool()
elsewhere = new_spool(ams_slot="AMS 1 · Slot 1", printer_id="p2")
with db.session(write=True) as c:
    for i, fid in ((mine, "GFA00"), (other, "GFG99"), (elsewhere, "GFA00")):
        kvalues.remember(c, i, {"name": "Green", "filament_id": fid, "k": .024}, "0.4")


def keeps(i):
    with db.session() as c:
        return json.loads(c.execute("SELECT k_profile FROM spools WHERE id = ?", (i,)).fetchone()[0] or "null")


sent.clear()
do(t, "kset", cali_idx=3, name="Greener", k=0.025)
f = sent[0]["print"]["filaments"][0]
ok("changed: the number and what else belongs to it stay", (f["cali_idx"], f["name"], f["k_value"], f["n_coef"], f["setting_id"]) == (3, "Greener", "0.025000", "1.400000", "GFSA00_17"), f)
ok("the spool follows", (keeps(mine)["name"], keeps(mine)["k"]) == ("Greener", .025), keeps(mine))
ok("not another filament, not a spool in another printer", keeps(other)["name"] == keeps(elsewhere)["name"] == "Green")
do(t, "kset", cali_idx=4, name="Fast", k=0.03)
ok("a high flow nozzle stays one", sent[-1]["print"]["filaments"][0]["nozzle_id"] == "HH00-0.4")
sent.clear()
do(t, "kdel", cali_idx=3)
ok("deleted", sent == [{"print": {"command": "extrusion_cali_del", "extruder_id": 0, "nozzle_id": "HS00-0.4", "filament_id": "GFA00",
                                  "cali_idx": 3, "nozzle_diameter": "0.4"}}], sent)
ok("and forgotten", keeps(mine) is None)
sent.clear()
wrong = lambda act="kset", **k: bool(said(lambda: do(t, act, **k))) and not sent
ok("no name", wrong(name=" ", k=.02) and wrong(name="x" * 41, k=.02) and wrong(k=.02))
ok("K out of range", all(wrong(name="a", k=k) for k in (0, -.1, 2, 1.9996, .0001, float("nan"), float("inf"), "0.02", True, None)))
ok("a name twice", wrong(name="Fast", k=.02))
ok("one of another filament", wrong("kdel", cali_idx=5) and wrong(cali_idx=5, name="a", k=.02))
ok("one that is not there", wrong("kdel", cali_idx=77) and wrong("kdel", cali_idx=-1) and wrong("kdel") and wrong("kdel", cali_idx="4"))
t.raw["print"]["gcode_state"] = "RUNNING"
ok("not while it prints", wrong(name="a", k=.02) and wrong("kdel", cali_idx=4))

t, sent = a1_with(takes=False)
ok("told when nothing changed", said(lambda: do(t, "kset", name="a", k=.02)) == "The printer did not take the change over")
t, sent = a1_with(raw=h2c())
ok("H2C: not here", wrong(name="a", k=.02) and wrong("kdel", cali_idx=3))
ok("H2C: not below it either", bool(said(t.k_change, "GFA00", 3, "", 0, True)) and not sent)

done()
