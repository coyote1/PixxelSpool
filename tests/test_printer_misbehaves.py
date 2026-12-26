"""A printer that answers late, twice or not at all, refuses, loses the connection in the middle of a command: what the page shows then, and
that nothing is sent twice or undone. Over MQTT and TLS, see fake_printer.py."""
import copy, json, threading, time
from helper import begin, done, ok
from printer_reports import a1, h2c
from fake_printer import connect, until
from filament_tool import bambu
from filament_tool.api import control, machines, printfiles, signin

begin(lan_control=True)
signin.adv_check = lambda: None
JOB = dict(subtask_id="88", task_id="88", subtask_name="Vase", gcode_file="Vase.3mf")


def ctl(action, **k) -> str:
    try:
        control.printer_ctl(type("R", (), {"state": None})(), {"printer": "p1", "action": action, **k})
    except Exception as e:
        return str(e)
    return ""


def card() -> dict:
    return machines._printer_card("p1", t)


# the answer repeats the command: an error that is gone must not come back with it
f, t = connect("039TESTA", a1(print_error=0x03009999, **JOB))
f.how["clean_print_error"] = {"after": .5}
threading.Timer(.2, lambda: f.say(print_error=0)).start()
ok("answered", ctl("answer", error=0x03009999, answer="close") == "")
ok("the error stays gone, the job is the same", not t.raw["print"]["print_error"] and not card()["messages"] and bambu.job(t.raw)["task"] == "88", t.raw["print"]["print_error"])
ok("“Cancel print?” answered when another print runs already: not that one", ctl("stop", task="87") == "This print is over already" and card()["task"] == "88" and not any("stop" in str(x) for x in f.got), f.got)
f.how["project_file"] = {"answer": "fail"}
r = t.start_print("/cache/New.gcode.3mf", "New", 1, [0], [{"ams_id": 0, "slot_id": 0}])
ok("a refused print is not the job", not r["ok"] and (bambu.job(t.raw)["name"], bambu.job(t.raw)["task"]) == ("Vase", "88") and "ams_mapping" not in t.raw["print"], bambu.job(t.raw))
f.send({"print": {"command": "project_file", "result": "success", "ams_mapping": [2, -1], "subtask_name": "New"}})
ok("one that starts says its slots (also from Bambu Studio)", until(lambda: t.raw["print"].get("ams_mapping") == [2, -1]) and bambu.job(t.raw)["name"] == "Vase")

# reported seconds later: the view keeps what was set, and does not hold on to it when nothing comes
f.how["print_speed"] = {"answer": "twice", "in": 1.2, "does": {"spd_lvl": 3}}
f.say(spd_lvl=2)
until(lambda: card()["ctl"]["speed"] == 2)
ok("speed", ctl("speed", level=3) == "" and t.raw["print"]["spd_lvl"] == 2)
seen = [(time.sleep(.3), card()["ctl"]["speed"])[1] for _ in range(6)]
ok("never jumps back", set(seen) == {3} and t.raw["print"]["spd_lvl"] == 3 and not t._held, seen)
f.say(spd_lvl=1)        # at the printer
ok("then its report counts", until(lambda: card()["ctl"]["speed"] == 1, 2))
f.how["print_speed"] = {}
ctl("speed", level=4)
ok("held", card()["ctl"]["speed"] == 4)
t._held = {k: (v, 0) for k, (v, _) in t._held.items()}
ok("not taken over: what it reports", card()["ctl"]["speed"] == 1)
f.how["print_speed"] = {"answer": "fail"}
ok("refused", "refused" in ctl("speed", level=2) and card()["ctl"]["speed"] == 1 and not t._holds())

# two switches of the AMS right after each other: the second takes the first along, its report comes later
real = {"id": "0", "info": "1", "humidity_raw": "30", "temp": "25", "tray": []}
f, t = connect("01PTESTA", {"gcode_state": "IDLE", "home_flag": 1 << 7, "ams": {"ams": [real], "insert_flag": False, "power_on_flag": False}})
f.how["ams_user_setting"] = {"in": 1, "does": lambda b: {"ams": {"insert_flag": b["tray_read_option"], "power_on_flag": b["startup_read_option"]}}}
ok("both switched", ctl("ams_option", key="insert", on=True) == ctl("ams_option", key="power_on", on=True) == "")
ok("both shown at once", [o["on"] for o in card()["ctl"]["ams"]][:2] == [True, True], card()["ctl"]["ams"])
until(lambda: t.raw["print"]["ams"]["power_on_flag"])
ok("the first stays on", f.report["ams"]["insert_flag"] and f.report["ams"]["power_on_flag"], f.report["ams"])
both = [threading.Thread(target=ctl, args=("ams_option",), kwargs={"key": k, "on": False}) for k in ("insert", "power_on")]
for x in both:
    x.start()
for x in both:
    x.join()
ok("tapped in the same moment: both are off", until(lambda: not f.report["ams"]["insert_flag"] and not f.report["ams"]["power_on_flag"]), f.report["ams"])

# the light is not answered: ignored, it does not stay on in the view
f.how["ledctrl"] = {"answer": None}
f.say(lights_report=[{"node": "chamber_light", "mode": "off"}])
until(lambda: t.raw["print"].get("lights_report"))
t.set_light(True)
light = lambda: t.raw["print"]["lights_report"][0]["mode"]
ok("shown at once, then what it reports", light() == "on" and until(lambda: light() == "off", 6), light())

# connected, but it takes nothing in: what is reported as not sent must not go out later
f.stuck = True
t.command({"print": {"command": "a"}})
time.sleep(.3)
t._mqtt.publish(f"device/{t._serial}/request", json.dumps({"print": {"command": "b", "x": "x" * 12_000_000}}))
try:
    t.start_print("/cache/New.gcode.3mf", "New", 1, [0], [{"ams_id": 0, "slot_id": 0}])
    said = ""
except ValueError as e:
    said = str(e)
f.stuck = False
time.sleep(2.5)
ok("a print that did not go out does not start later", "not connected" in said and "project_file" not in f.names(), (said, f.names()))

# the hotend rack
f, t = connect("31BTESTA", h2c())
f.how["nozzle_holder_ctrl"] = {"answer": "fail"}
ok("refused, it does not count as moving", "refused" in ctl("rack", to="a") and card()["ctl"]["rack"]["ok"] and "refused" in ctl("rack", to="b"))
f.how["nozzle_holder_ctrl"] = {"answer": None, "in": 5, "does": {"device": {"holder": {"pos": 1}}}}
f.got.clear()
ok("on its way", ctl("rack", to="a") == "" and not card()["ctl"]["rack"]["ok"] and "busy" in ctl("rack", to="b") and f.names() == ["nozzle_holder_ctrl"])
ok("there: free again", until(lambda: card()["ctl"]["rack"] == {"at": "a", "ok": True}, 4), card()["ctl"]["rack"])
noz = copy.deepcopy(f.report["device"]["nozzle"])
noz.update(info=[n for n in noz["info"] if n["id"] != 17], exist=noz["exist"] & ~(1 << 17))
ok("a 0.6 mm hotend in the rack", .6 in bambu.nozzle_sizes(t.snapshot()))
f.send({"print": {"command": "push_status", "device": {"nozzle": noz}}})
ok("taken out: gone", until(lambda: .6 not in bambu.nozzle_sizes(t.snapshot()), 2) and card()["rack"][1].get("empty"), card()["rack"][1])

# the connection ends in the middle of a command: nobody knows whether it went through
f.how["calibration"] = {"cut": 1}
ok("said, not taken as done", "connection to the printer was lost" in ctl("calibrate", steps=["bed"]))
ok("… and nothing starts until the printer says what it does", control.starting("p1"))
t.fresh, t.state["status"] = False, "connected"
t.raw["print"]["print_error"] = 0x03009999
ok("no answer to an error from before", "not reported its state" in ctl("answer", error=0x03009999, answer="close"))
control.start_pending.clear()

# the table of flow dynamics profiles is lost once after a change
f, t = connect("039TESTB", a1())
rows, asked = [{"cali_idx": 1, "name": "A", "filament_id": "GFA00", "k_value": "0.02", "n_coef": "0"}], []


def table(msg, was=f._request):
    b = next(iter(msg.values()))
    if b.get("command") != "extrusion_cali_get":
        return was(msg)
    asked.append(1)
    if len(asked) != 2:
        f.send({"print": {**b, "filaments": rows}})


f._request, f.how["extrusion_cali_set"] = table, {}
waits, bambu.K_WAITS = bambu.K_WAITS, (.1, .1, .1)
request = t.request
t.request = lambda payload, wait=4, shown=None: request(payload, 1, shown)
threading.Timer(.4, lambda: rows[0].update(k_value="0.03")).start()
try:
    said = t.k_change("GFA00", 1, "A", .03)["k"]
except Exception as e:
    said = str(e)
ok("asked again", said == .02 and len(asked) >= 3, (said, len(asked)))

# a print file is on its way to the printer: nothing moves meanwhile
printfiles.reprinting.add("p1")
f.got.clear()
ok("no loading then", "on its way" in ctl("load", entity="bambu:0") and not f.got)
ok("pausing is no question of that", ctl("speed", level=2) == "")
printfiles.reprinting.clear()

# empty entries in the lists of a report: the card of the printer stays
state = {"print": h2c(lights_report=[{"node": "chamber_light", "mode": "on"}])}
whole = bambu.printer_view(copy.deepcopy(state), "H2C")
for lists in ([None], [{"id": None, "temp": 25}], [None, {"id": 0, "temp": 30}]):
    says = {"print": {"device": {"extruder": {"info": copy.deepcopy(lists)}, "nozzle": {"info": copy.deepcopy(lists)}}, "lights_report": [None]}}
    now = copy.deepcopy(state)
    bambu.drop_nulls(says)
    seen = bambu.printer_view(bambu.merge(now, says), "H2C")
    ok(f"a report with empty entries: {lists}", seen["light"] == "on" and len(seen["mounted"]) == len(whole["mounted"]) and len(seen["rack"]) == len(whole["rack"]), seen)

done()
