"""The button “Put back” in the message on the phone or watch, and what Home Assistant gets: camera and picture of the print."""
from helper import AT_ONCE, begin, done, mock_printer, ok
from filament_tool import bambu, camera, db, habuttons, hapush, logic, notices, push, settings, stats
from filament_tool.watcher import Watcher
from filament_tool.api import access, hass, machines

begin(lang="de", language="de", return_min=1)
hass.broadcast = lambda m: None
sent = []
hapush._config = lambda: {"managed": False, "url": "http://x", "token": "t"}
hapush._call = lambda cfg, m, path, body=None, *a, **k: sent.append((path, body)) or {}
started = []
habuttons.start = lambda: started.append(1)
push.threading = hapush.threading = habuttons.threading = AT_ONCE
ok("no phone: nobody listens", not habuttons.wanted())
with push.ha_edit() as ha:
    ha["phones"] = ["mobile_app_test"]
ok("kind off: nobody listens", not habuttons.wanted())
push.set_kinds(["print"])
ok("print only: not", not habuttons.wanted())
push.set_kinds(push.KINDS)
ok("listens now", habuttons.wanted())
with db.session(write=True) as c:
    pid = c.execute("SELECT id FROM products LIMIT 1").fetchone()[0]
    slots = [r[0] for r in c.execute("SELECT id FROM slots WHERE kind='cabinet' LIMIT 2")]
    for i, s in enumerate(slots):
        c.execute("INSERT INTO spools (id,product_id,slot_id,in_cabinet,status,needs_return,tray_uid) VALUES (?,?,?,1,'in_use',1,?)",
                  (9001 + i, pid, s, f"T{i}"))
        logic.log(c, 9001 + i, "from_ams", "A1")
state = lambda i: dict(db.connect().execute("SELECT status,needs_return,slot_id FROM spools WHERE id=?", (i,)).fetchone())
machines._push_removed([9001])
b = sent[-1][1]["data"]["actions"]
ok("message has the button", len(b) == 1 and b[0]["title"] == "Zurückgelegt"
   and b[0]["action"].startswith("PIXXELSPOOL_BACK_9001_"), b)
ok("listening started", started)
name = b[0]["action"]
tap = lambda n: habuttons.handle({"event_type": "mobile_app_notification_action", "data": {"action": n}})
habuttons.on_tap = hass._message_button
for n in ("PIXXELSPOOL_BACK_9001_1x", "PIXXELSPOOL_BACK_9001_99999999", "OTHER", None, 5, "PIXXELSPOOL_BACK_",
          "PIXXELSPOOL_BACK_77777_1"):
    tap(n)
ok("foreign names do nothing", state(9001)["needs_return"] == 1)
tap(name.lower())
ok("tap puts it back", state(9001) == {"status": "stored", "needs_return": 0, "slot_id": slots[0]}, state(9001))
ok("only this one", state(9002)["needs_return"] == 1)
events_of = lambda: db.connect().execute("SELECT COUNT(*) FROM events WHERE spool_id=9001").fetchone()[0]
n = events_of()
tap(name)
ok("second tap: nothing", events_of() == n)
with db.session(write=True) as c:
    c.execute("UPDATE spools SET needs_return=1,status='in_use' WHERE id=9001")
    logic.log(c, 9001, "from_ams", "A1")
tap(name)
ok("an old message does nothing the next time", state(9001)["needs_return"] == 1)
with db.session(write=True) as c:
    c.execute("UPDATE spools SET ams_slot='x' WHERE id=9002")
name2 = notices.back_button(db.connect(), 9002)[0][0]
tap(name2)
ok("back in the AMS: nothing", state(9002)["needs_return"] == 1)
with db.session(write=True) as c:
    c.execute("UPDATE spools SET ams_slot=NULL WHERE id=9002")
    c.execute("UPDATE events SET ts=datetime('now','localtime','-10 minutes') WHERE spool_id=9002")
sent.clear()
w = Watcher(lambda: {}, lambda p: "", lambda: None, lambda p: None, lambda: None)
w._returns()
ok("reminder has it too", any(m[1]["data"].get("actions", [{}])[0].get("action") == name2 for m in sent), sent)
push.notify("stock", "Spool almost empty", [])
ok("others have none", "actions" not in sent[-1][1]["data"])

# what Home Assistant gets
t = mock_printer("p1")
bambu.get = lambda p: {"on": True, "serial": "", "ip": "1", "code": "c"} if p == "p1" else None
camera.jpeg_camera = lambda c: True
settings.save({"camera": "off"})
ok("camera off", hass._ha_camera("p1") is False)
settings.save({"camera": "eco"})
ok("camera on", hass._ha_camera("p1") is True)
ok("unknown printer", hass._ha_camera("zz") is False)
t.raw = {"print": {"gcode_state": "RUNNING", "subtask_name": "Vase", "task_id": "77", "subtask_id": "77",
                   "gcode_file": "plate_1.gcode"}}
t.snapshot = lambda: t.raw
ok("no picture yet", hass._ha_picture("p1") is None and hass.ha_picture("p1").status_code == 404)
job = bambu.job(t.raw)
stats.save_thumb(job["task"] or job["name"], job["name"], b"\x89PNG big", b"\x89PNG s")
p = hass._ha_picture("p1")
ok("the big picture", p and p.read_bytes() == b"\x89PNG big", p)
ok("key opens the three", all(access._HA_KEY_PATHS.get(x) == "GET" for x in ("/api/camera/snapshot", "/api/camera/stream",
        "/api/ha/picture")))

done()
