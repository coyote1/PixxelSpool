"""The buttons in the message about a spool to put back on the phone or watch, and what Home Assistant gets: camera and picture of the print."""
import copy
import json
import re
import sqlite3
from helper import AT_ONCE, begin, done, mock_printer, ok
from filament_tool import actions, bambu, camera, db, habuttons, hapush, logic, push, settings, stats, taps
from filament_tool.watcher import Watcher
from filament_tool.api import access, hass, machines

begin(lang="de", language="de", return_min=1)
hass.broadcast = lambda m: None
sent = []
hapush._config = lambda: {"managed": False, "url": "http://x", "token": "t"}
hapush._call = lambda cfg, m, path, body=None, *a, **k: sent.append((path, copy.deepcopy(body))) or {}
habuttons.hears = lambda: True
push.threading = hapush.threading = habuttons.threading = AT_ONCE
ok("no phone: nobody listens", not habuttons.wanted())
with push.ha_edit() as ha:
    ha["phones"] = ["mobile_app_test", "mobile_app_other"]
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
acts = lambda n=-1: sent[n][1]["data"].get("actions") or []
b = acts()
ok("one spool, all, no reminder", [x["title"] for x in b] == ["Zurückgelegt", "Alle 2 zurückgelegt", "Nicht mehr erinnern"], b)
ok("random names, one for each", len({x["action"] for x in b}) == 3 and all(re.fullmatch(r"PIXXELSPOOL_[0-9A-F]{24}_[0-9A-F]{6}", x["action"]) for x in b), b)
machines._push_removed([9001])
ok("other names in every message", not {x["action"] for x in b} & {x["action"] for x in acts()})
first, b = b, acts()
habuttons.on_tap = taps.tapped
tap = lambda n: habuttons.handle({"event_type": "mobile_app_notification_action", "data": {"action": n}})
events_of = lambda i=9001: db.connect().execute("SELECT COUNT(*) FROM events WHERE spool_id=?", (i,)).fetchone()[0]


def out(i, **k):
    """Taken out of the AMS once more."""
    with db.session(write=True) as c:
        c.execute("UPDATE spools SET needs_return=1,status='in_use',ams_slot=NULL WHERE id=?", (i,))
        logic.log(c, i, "from_ams", "A1")
    sent.clear()


def later(seconds):
    """The buttons are older by this."""
    d = json.loads(taps.PATH.read_text())
    for e in d.values():
        e["until"] -= seconds
        if "done" in e:
            e["done"] -= seconds
    taps.PATH.write_text(json.dumps(d))


name = b[0]["action"]
sent.clear()
for n in ("PIXXELSPOOL_" + "A" * 24, name[:-9] + ("11_" if name[-9:-7] == "00" else "00_") + name[-6:], "PIXXELSPOOL_BACK_9001_1", "OTHER", None, 5, "PIXXELSPOOL_"):
    tap(n)
ok("foreign names do nothing, nobody hears of it", state(9001)["needs_return"] == 1 and not sent, sent)
tap(name.lower())
ok("tap puts it back", state(9001) == {"status": "stored", "needs_return": 0, "slot_id": slots[0]}, state(9001))
ok("only this one", state(9002)["needs_return"] == 1)
ok("its message goes from every phone, nothing else is said", [(p[-6:], x["message"], x["data"]["tag"]) for p, x in sent]
   == [("p_test", "clear_notification", "pixxelspool-removed:9001"), ("_other", "clear_notification", "pixxelspool-removed:9001")], sent)
sent.clear()
n = events_of()
tap(name)
tap(name)
ok("a double tap: nothing", events_of() == n and not sent, sent)
later(120)
tap(name)
ok("later: it says that it is back", events_of() == n and len(sent) == 1 and sent[0][0].endswith("mobile_app_other")      # only where it was tapped
   and sent[0][1]["title"] == "Schon zurückgelegt" and sent[0][1]["data"]["tag"] == "pixxelspool-removed:9001", sent)
sent.clear()
tap(first[0]["action"])
ok("the other phone or an earlier message, too", events_of() == n and len(sent) == 1 and not acts(), sent)
out(9001)
tap(first[1]["action"])
ok("an old message leaves the spool that is out again, but takes the other one", state(9001)["needs_return"] == 1 and state(9002)["needs_return"] == 0)
out(9001)
later(120)
tap(first[0]["action"][:-7])
ok("not known on which phone: all of them", state(9001)["needs_return"] == 1 and len(sent) == 2 and "veraltet" in sent[1][1]["message"], sent)

# all of them
out(9002)
out(9001)
machines._push_removed([9001])
b = acts()
sent.clear()
tap(b[1]["action"])
ok("all put back", not state(9001)["needs_return"] and not state(9002)["needs_return"] and all(x["message"] == "clear_notification" for _, x in sent), sent)
out(9002)
out(9001)
with db.session(write=True) as c:
    c.execute("UPDATE events SET ts=datetime('now','localtime','-2 days') WHERE spool_id=9002")
machines._push_removed([9001])
ok("not one that lies outside for days", [x["title"] for x in acts()] == ["Zurückgelegt", "Nicht mehr erinnern"], acts())

# the database is busy
put_back, b = actions.put_back, acts()


def locked(*a):
    raise sqlite3.OperationalError("database is locked")


actions.put_back = locked
sent.clear()
tap(b[0]["action"])
ok("not carried out: the phone hears of it", state(9001)["needs_return"] == 1 and len(sent) == 1 and "nicht geklappt" in json.dumps(sent[0][1]), sent)
actions.put_back = put_back
sent.clear()
tap(b[0]["action"])
ok("... and the button still works", state(9001)["needs_return"] == 0, sent)
out(9001)
machines._push_removed([9001])

# it moved meanwhile
b = acts()
with db.session(write=True) as c:
    c.execute("UPDATE spools SET ams_slot='x' WHERE id=9001")
sent.clear()
tap(b[0]["action"])
ok("in the AMS again", state(9001)["needs_return"] == 1 and sent[0][1]["title"] == "Wieder im AMS" and not acts(), sent)
with db.session(write=True) as c:
    free = c.execute("SELECT id FROM slots WHERE kind='cabinet' AND id NOT IN (SELECT slot_id FROM spools WHERE slot_id IS NOT NULL) LIMIT 1").fetchone()[0]
    c.execute("UPDATE spools SET ams_slot=NULL, slot_id=? WHERE id=9001", (free,))
sent.clear()
later(120)
tap(b[0]["action"])
ok("another slot now: asked again with it", state(9001)["needs_return"] == 1 and free in sent[0][1]["message"] and acts()[0]["title"] == "Zurückgelegt", sent)
tap(acts()[0]["action"])
ok("that one works", state(9001)["needs_return"] == 0 and state(9001)["slot_id"] == free)
out(9001)
machines._push_removed([9001])
b = acts()
later(3 * 86400)
sent.clear()
tap(b[0]["action"])
ok("too late: it says so", state(9001)["needs_return"] == 1 and "veraltet" in sent[0][1]["message"], sent)
machines._push_removed([9001])
b = acts()
with db.session(write=True) as c:
    c.execute("UPDATE spools SET status='empty',needs_return=0,slot_id=NULL WHERE id=9001")
sent.clear()
tap(b[0]["action"])
ok("used up meanwhile", state(9001)["status"] == "empty" and "veraltet" in sent[0][1]["message"], sent)

# the reminder
w = Watcher(lambda: {}, lambda p: "", lambda: None, lambda p: None, lambda: None)
age = lambda: db.connect().executescript("UPDATE events SET ts=datetime('now','localtime','-10 minutes') WHERE spool_id=9002")
out(9002)
age()
w._returns()
ok("reminder has the button too", [x["title"] for x in acts()] == ["Zurückgelegt"], sent)
size = len(taps._load())
w._returns()
ok("no new buttons at every look", len(taps._load()) == size)
tap(acts()[0]["action"])
ok("and it works", state(9002)["needs_return"] == 0)
out(9002)
db.connect().executescript("UPDATE events SET ts=datetime('now','localtime','-3 minutes') WHERE spool_id=9002")
machines._push_removed([9002])
tap(acts()[1]["action"])
sent.clear()
w._returns()
ok("no reminder for this one", not sent and state(9002)["needs_return"] == 1, sent)
settings.save({"return_min": 0})
machines._push_removed([9002])
ok("no reminders: no such button", [x["title"] for x in acts()] == ["Zurückgelegt"], acts())

# nobody hears the taps
habuttons.hears = lambda: False
machines._push_removed([9002])
ok("no buttons then", "actions" not in sent[-1][1]["data"])
habuttons.hears = lambda: True
push.set_kinds(["print"])
d = json.loads(taps.PATH.read_text())
ok("listens as long as a button waits", habuttons.wanted())
later(3 * 86400)
ok("then no more", not habuttons.wanted())
size = len(taps._load())
machines._push_removed([9002])
ok("kind off: no buttons made", len(taps._load()) == size)
push.set_kinds(push.KINDS)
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
