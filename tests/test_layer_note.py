"""“Tell me at a layer”: one message when the running print reaches it, only for this print, and never in the way of anything else."""
import importlib
import json
import sqlite3
import threading
from helper import AT_ONCE, Client, Clock, begin, clear, done, new_spool, notes, ok, printer, prints, put_in, report, step, tray, unit, used, watcher
from filament_tool import auth, db, layernote, live, notices, push
from filament_tool.main import app

begin()
c = Client(app)
sent = []
push.threading = AT_ONCE
T1 = "/api/printer/t1/layer_note"


def start(pid="t1", **k):
    """A print runs at layer 10 of 200."""
    p = printer(pid, **k)
    push.send = lambda *a, **k: sent.append(a) or {"sent": 1, "failed": 0}
    report(p, gcode_state="RUNNING", subtask_name="Vase", task_id="11", subtask_id="11", mc_percent=5, mc_remaining_time=90, layer_num=10, total_layer_num=200)
    return p


def fresh(**k):
    clear()
    sent.clear()
    layernote._notes.clear()
    layernote.PATH.unlink(missing_ok=True)
    layernote.time = Clock()
    return start(**k)


def put(layer, task="11", url=T1):
    return c.put(url, json={"layer": layer, "task": task})


def restart():
    """PixxelSpool starts again: only what is in the file is known."""
    clock = layernote.time
    importlib.reload(layernote)
    layernote.time = clock


def told():
    layernote.look_all()
    return [(t, a) for t, a in notes() if t.startswith("Layer")]


card = lambda i=0: c.get("/api/printer").json()["printers"][i]
VASE = [("Layer {2} reached: {0}", ["Vase", "", 50])]

# ---------------------------------------------------------------- once, at the layer or behind it
p = fresh()
ok("nothing set", card()["layer_note"] is None)
r = put(50)
ok("set", r.status_code == 200 and r.json() == {"layer": 50} and card()["layer_note"] == 50, r.text)
ok("not yet", told() == [])
report(p, layer_num=49)
ok("the layer before", told() == [] and card()["layer_note"] == 50)
report(p, layer_num=50)
ok("reached", told() == VASE, notes())
ok("once, and gone", told() == VASE and card()["layer_note"] is None and json.loads(layernote.PATH.read_text()) == {})
report(p, layer_num=50)
report(p, gcode_state="PAUSE")
report(p, gcode_state="RUNNING", layer_num=51)
ok("the same report again, a pause: still once", told() == VASE)
ok("another one in the same print", put(60).status_code == 200)
report(p, layer_num=75)
ok("layers left out by the printer", told() == VASE + [("Layer {2} reached: {0}", ["Vase", "", 60])], notes())
report(p, gcode_state="PAUSE", layer_num=80)
put(90)
ok("set in a pause", told()[2:] == [])
report(p, layer_num=90)
ok("reached while it pauses", len(told()) == 3)
report(p, gcode_state="RUNNING")
ok("and not again when it goes on", len(told()) == 3)

# ---------------------------------------------------------------- change, take away
p = fresh()
put(50)
ok("changed", put(80).json() == {"layer": 80})
report(p, layer_num=60)
ok("the old layer says nothing", told() == [])
r = c.delete(T1)
ok("taken away", r.status_code == 200 and r.json() == {"layer": None} and card()["layer_note"] is None)
report(p, layer_num=90)
ok("no message then", told() == [])
ok("taken away twice", c.delete(T1).status_code == 200)

# ---------------------------------------------------------------- what is asked is looked at closely
p = fresh()
for bad in (10, 9, 0, -5, 201, 10 ** 30, "50", 50.0, 50.5, True, None, [50], {"a": 1}):
    r = put(bad)
    ok(f"refused: {bad!r}", r.status_code == 409 and not layernote._notes, r.text)
ok("the last layer", put(200).status_code == 200)
c.delete(T1)
ok("the next one", put(11).status_code == 200)
c.delete(T1)
for task in ("10", "", None, 11, ["11"]):
    ok(f"another print: {task!r}", put(50, task).status_code == 409)
ok("no task", c.put(T1, json={"layer": 50}).status_code == 409)
ok("no body", c.put(T1).status_code == 422 and c.put(T1, json=[1]).status_code == 422)
ok("unknown printer", put(50, url="/api/printer/xx/layer_note").status_code == 409 and c.delete("/api/printer/xx/layer_note").status_code == 409)
for k in ({"total_layer_num": 0}, {"layer_num": "x"}, {"gcode_file": "/usr/etc/print/auto_cali_for_user.gcode"}, {"gcode_state": "PREPARE"},
          {"gcode_state": "FINISH"}, {"gcode_state": "FAILED"}, {"gcode_state": "IDLE"}):
    p = fresh()
    report(p, **k)
    ok(f"nothing to wait for: {k}", put(50).status_code == 409 and not layernote._notes)
p = fresh()
p.fresh = False
ok("connection lost", put(50).status_code == 409)
p.fresh, p.state["status"] = True, "error"
ok("not connected", put(50).status_code == 409)

# ---------------------------------------------------------------- only for this print
for end in ("FINISH", "FAILED", "IDLE"):
    p = fresh()
    put(50)
    report(p, gcode_state=end, layer_num=30)
    ok(f"{end}: gone", told() == [] and not layernote._notes)
    report(p, gcode_state="RUNNING", subtask_name="Box", task_id="12", subtask_id="12", layer_num=60)
    ok(f"{end}: nothing in the next print", told() == [])
p = fresh()
put(50)
report(p, gcode_state="FAILED", layer_num=50)
ok("cancelled behind it: no message", told() == [] and not layernote._notes)
p = fresh()
put(50)
report(p, subtask_name="Box", task_id="12", subtask_id="12", layer_num=60)
ok("another print, the end of the one before not seen", told() == [] and not layernote._notes)
p = fresh()
put(200)
layernote.look_all()
report(p, gcode_state="FINISH", layer_num=200, mc_percent=100)
ok("the last layer came with the end", len(told()) == 1 and not layernote._notes)
p = fresh()
put(50)
layernote.look_all()
layernote.time.go(3600)
report(p, gcode_state="FINISH", layer_num=200, mc_percent=100)
ok("over long since: “Print finished” says it", told() == [] and not layernote._notes)

LOCAL = {"task_id": "0", "subtask_id": "0"}
p = fresh()
report(p, **LOCAL)
ok("started at the printer", put(50, "local::Vase").status_code == 200)
report(p, layer_num=20)
layernote.look_all()
report(p, layer_num=19)
ok("a report out of turn", told() == [] and layernote._notes)
report(p, gcode_state="FINISH")
report(p, gcode_state="PREPARE", layer_num=0)
report(p, gcode_state="RUNNING", layer_num=60)
ok("the same file again: another print", told() == [] and not layernote._notes, notes())
p = fresh()
report(p, **LOCAL)
put(50, "local::Vase")
report(p, task_id="77", subtask_id="77", layer_num=12)
ok("its id came later", told() == [] and layernote._notes)
report(p, layer_num=50)
ok("still the same print", told() == VASE)

# ---------------------------------------------------------------- the connection, a restart
p = fresh()
put(50)
p.fresh, p.state["status"] = False, "error"
report(p, layer_num=70)
ok("out of reach: it waits", told() == [] and layernote._notes)
p.state["status"] = "connected"
ok("connected, nothing reported yet", told() == [] and layernote._notes)
p.fresh = True
ok("told with the first report", told() == VASE)

p = fresh()
put(50)
restart()
p = start()
ok("kept over a restart", layernote.of("t1") == 50 and told() == [])
report(p, layer_num=55)
ok("and told", told() == VASE)
restart()
ok("not once more after the next", told() == VASE and not layernote._notes)
push._save({"subs": [{"id": "x", "endpoint": "https://x", "keys": {}}]})
p = fresh()
put(50)
keep = layernote.PATH.read_bytes()
report(p, layer_num=50)
told()
layernote.PATH.write_bytes(keep)        # killed after the message, before it was noted
restart()
ok("killed in between: still one message", told() == VASE and not layernote._notes and len(sent) == 1, (notes(), sent))
p = fresh()
put(50)
restart()
p = start()
report(p, subtask_name="Box", task_id="12", subtask_id="12", layer_num=60)
ok("another print runs after the restart", told() == [] and not layernote._notes)
p = fresh()
report(p, **LOCAL)
put(50, "local::Vase")
report(p, layer_num=40)
layernote.time.go(100)
layernote.look_all()
restart()
p = start()
report(p, **LOCAL, layer_num=5)
ok("the same file from the start after the restart", told() == [] and not layernote._notes)
for text in ("", "[]", "{", '{"t1": 5}', '{"t1": {"layer": "50"}}', '{"t1": {"id": "a", "layer": true, "task": "11", "name": "", "seen": 1}}'):
    layernote.PATH.write_text(text)
    restart()
    ok(f"a damaged file: {text}", layernote._notes == {} and told() == [])

# ---------------------------------------------------------------- the message
p = fresh()
push.set_kinds([])
put(50)
report(p, layer_num=50)
told()
ok("a push without a kind switched on, at once", [(s[0], s[1], s[4]) for s in sent] == [("🔔 Layer 50 reached", "Vase", "high")] and sent[0][2] == "/#go=printer%3A" + p.pid, sent)
notices.add("print", "finish:9", "Print finished: {0}", ["Vase"], "ok")
ok("the others stay off", len(sent) == 1)
from filament_tool import hapush
later = []
hapush.send_later = lambda *a, **k: later.append((a, k))
push._save({"ha": {"phones": ["mobile_app_x"]}})
p = fresh()
put(50)
report(p, layer_num=50)
told()
ok("through Home Assistant with the camera", len(later) == 1 and later[0][1]["printer"] == "t1", later)
push._save({})

# ---------------------------------------------------------------- two printers
p = fresh()
q = start("t2", alone=False)
put(50)
c.put("/api/printer/t2/layer_note", json={"layer": 50, "task": "11"})
report(q, layer_num=50)
layernote.look_all()
ok("each its own", set(layernote._notes) == {"t1"} and len(notes()) == 1 and notes()[0][0] == "Layer {2} reached on {1}: {0}", notes())
live.printers.pop("t1")
layernote.look_all()
ok("the printer was removed", not layernote._notes)

# ---------------------------------------------------------------- something goes wrong
p = fresh()
put(50)
report(p, layer_num=50)
add = notices.add
notices.add = lambda *a, **k: (_ for _ in ()).throw(sqlite3.OperationalError("database is locked"))
ok("the database is busy: it is not lost", told() == [] and layernote._notes)
notices.add = add
ok("told at the next look", told() == VASE)
save = layernote.jsonfile.save


def full(path, *a, **k):
    raise OSError(28, "No space left on device")


p = fresh()
layernote.jsonfile.save = full
ok("disk full: said, nothing half set", put(50).status_code == 507 and not layernote._notes)
layernote.jsonfile.save = save
put(50)
layernote.jsonfile.save = full
report(p, layer_num=50)
ok("disk full at the layer: told once", told() == VASE and told() == VASE and not layernote._notes)
layernote.jsonfile.save = save


def whole_print(note, broken):
    """A print from the start to its booking: (its notices, what was booked, the stock)."""
    clear()
    layernote._notes.clear()
    w = watcher()
    p = printer(weights={"AMS 1 · Slot 1": 40})
    step(p, w, gcode_state="IDLE", ams=unit(tray(0), bits="1"))
    s = new_spool(remain_pct=100, weighed=1)
    put_in("AMS 1 · Slot 1", s)
    step(p, w, gcode_state="RUNNING", subtask_name="Box", task_id="21", subtask_id="21", mc_percent=1, mc_remaining_time=60, layer_num=1, total_layer_num=100, ams_mapping=[0])
    if note:
        ok("set", put(50, "21").status_code == 200)
    real = layernote.look, layernote.of, layernote._same
    if broken:
        layernote._same = lambda *a: 1 / 0
        layernote._notes["t1"] = "nonsense" if broken == "data" else layernote._notes["t1"]
    for n in (30, 60, 99):
        step(p, w, mc_percent=n, layer_num=n)
        layernote.look_all()
        ok("the card is there", card()["layers"] == 100 and card()["state"] == "running", card())
    step(p, w, gcode_state="FINISH", mc_percent=100, layer_num=100)
    layernote.look_all()
    layernote.look, layernote.of, layernote._same = real
    with db.session() as conn:
        left = conn.execute("SELECT remain_pct FROM spools WHERE id = ?", (s,)).fetchone()[0]
    return [n for n in notes() if not n[0].startswith("Layer")], [(x["state"], x["grams"], len(used(x))) for x in prints()], left


plain = whole_print(False, None)
ok("booked", len(plain[1]) == 1 and plain[1][0][1] == 40 and plain[2] < 100, plain)
ok("the same with a layer set", whole_print(True, None) == plain)
ok("the same when the module fails", whole_print(True, "code") == plain)
ok("the same when its data is broken", whole_print(True, "data") == plain)

# ---------------------------------------------------------------- behind the sign-in
p = fresh()
auth.set_password("a-long-password")
ok("not without signing in", put(50).status_code == 401 and c.delete(T1).status_code == 401 and not layernote._notes)
c.cookies = {}
ok("not from another website", c.put(T1, json={"layer": 50, "task": "11"}, headers={"sec-fetch-site": "cross-site"}).status_code in (401, 403) and not layernote._notes)
auth.disable()
ok("nor without a password", c.put(T1, json={"layer": 50, "task": "11"}, headers={"sec-fetch-site": "cross-site"}).status_code == 403 and not layernote._notes)

# ---------------------------------------------------------------- the thread of its own
p = fresh()
layernote.EVERY = .05
layernote.start()
put(50)
report(p, layer_num=50)
for _ in range(100):
    if not layernote._notes:
        break
    threading.Event().wait(.05)
ok("it looks by itself", [n for n in notes() if n[0].startswith("Layer")] == VASE, notes())
done()
