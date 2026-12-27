"""A planned print whose build plate nobody confirmed: asked before its time, with a button on the phone and the watch."""
import copy
import json
import time
from helper import AT_ONCE, Queue, done, ok
from filament_tool import db, habuttons, hapush, planned, planned_check, push, taps

rig = Queue()
planned_check.NIGHT = (24, 0)       # the test runs at any time of day
sent = []
hapush._config = lambda: {"managed": False, "url": "http://x", "token": "t"}
hapush._call = lambda cfg, m, path, body=None, *a, **k: sent.append(copy.deepcopy(body)) or {}
hapush._picture = lambda pid: "/media/x.jpg"
habuttons.hears = lambda: True
habuttons.on_tap = taps.tapped
push.threading = hapush.threading = habuttons.threading = AT_ONCE
with push.ha_edit() as ha:
    ha["phones"] = ["mobile_app_test"]
tap = lambda n: habuttons.handle({"event_type": "mobile_app_notification_action", "data": {"action": n}})
asked = lambda: [m for m in sent if (m["data"].get("tag") or "").startswith("pixxelspool-") and m["data"].get("actions")]


def soon(q, seconds=1800):
    with db.session(write=True) as c:
        c.execute("UPDATE queue SET start_at=? WHERE id=?", (time.time() + seconds, q))


def fresh(clear=None, **k):
    rig.reset()
    sent.clear()
    db.connect().executescript("DELETE FROM notices")
    rig.report.update(gcode_state="FINISH", task_id="300", subtask_id="300")
    return rig.plan(clear=clear, **k)


q = fresh(clear=True)
soon(q)
rig.look()
ok("confirmed: nobody asks", not sent, sent)
q = fresh()
rig.look()
ok("not an hour before", not sent, sent)
soon(q)
rig.look()
rig.look()
m = sent[0] if sent else {}
ok("asked once, with one button and the picture", len(sent) == 1 and [x["title"] for x in m["data"]["actions"]] == ["It is empty"]
   and m["data"]["image"] and m["title"].startswith("Planned for ") and m["message"].endswith("Is the build plate empty?"), sent)
sent.clear()
name = m["data"]["actions"][0]["action"]
tap(name)
ok("confirmed, and it says when it starts", rig.entry(q)["clear"] is True and len(sent) == 1 and sent[0]["title"].startswith("Confirmed. Starts at ")
   and "actions" not in sent[0]["data"] and not rig.sent, sent)
tap(name)
ok("a double tap: nothing", len(sent) == 1)
rig.report.update(gcode_state="RUNNING", task_id="301", subtask_id="301")
rig.look()
ok("a print began: open again", rig.entry(q)["clear"] is False)
sent.clear()
d = json.loads(taps.PATH.read_text())
for e in d.values():
    e.pop("done", None)
taps.PATH.write_text(json.dumps(d))
tap(name)
ok("while it prints: said why", rig.entry(q)["clear"] is False and sent and "still printing" in sent[0]["message"], sent)
rig.report.update(gcode_state="FINISH")
sent.clear()
tap(name)
ok("the button from before that print does not count", rig.entry(q)["clear"] is False and "out of date" in sent[0]["message"], sent)
sent.clear()
rig.look()
ok("asked again after it", len(asked()) == 1 and asked()[0]["data"]["actions"][0]["action"] != name, sent)
name = asked()[0]["data"]["actions"][0]["action"]
soon(q, 1700)
sent.clear()
tap(name)
ok("another time by now: out of date", rig.entry(q)["clear"] is False and "out of date" in sent[0]["message"], sent)
q = fresh()
soon(q, 1000)
rig.look()
b = asked()[0]["data"]["actions"][0]["action"]
d = json.loads(taps.PATH.read_text())
soon(q, 60)
at = rig.entry(q)["start_at"]
for e in d.values():
    e["at"] = at
taps.PATH.write_text(json.dumps(d))
tap(b)
ok("right before the start: not from here, a tap never starts a print", rig.entry(q)["clear"] is False and not rig.sent, sent)

# at night nobody is woken
planned_check.NIGHT = (22, 7)
at = lambda h, m=0, day=0: time.mktime((2027, 1, 14 + day, h, m, 0, 0, 0, -1))
ok("by day 45 minutes before", planned._ask_from(at(18)) == at(17, 15) and planned._ask_from(at(22, 30)) == at(21, 45))
ok("for the night at 21:00", planned._ask_from(at(23)) == at(21) and planned._ask_from(at(3, day=1)) == at(21) and planned._ask_from(at(7, 30, 1)) == at(21))
ok("in the morning as by day", planned._ask_from(at(7, 45)) == at(7))
q = fresh()
soon(q)
planned_check.night, planned._ask_from = lambda t: True, lambda t: 0
rig.look()
ok("in the bell only", not sent and rig.last()[0].startswith("Planned for "), sent)

done()
