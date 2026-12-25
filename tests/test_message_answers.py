"""Answers to a message of the printer: which ones it takes, the exact messages, and nothing that is not asked."""
import json
from helper import begin, done, ok
from printer_reports import a1, h2c, printer
from filament_tool import bambu, db, hms, settings
from filament_tool.api import control, machines
from filament_tool.logic import InventoryError

begin(lan_control=True)
control.signin.adv_check = lambda: None
bambu.get = lambda p: {"id": p, "ip": "x", "serial": "", "on": True}
E = lambda code: int(code.replace("-", ""), 16)
# the list of the H2C as Bambu Lab publishes it (a few lines of it), none for the A1
(db.DATA_DIR / "hms-31B-actions.json").write_text(json.dumps({
    "03008013": [2], "07FF8007": [7, 8], "07FF8011": [4, 6], "0300800A": [27, 28], "05008001": [27, 5], "0300800B": [21, 22], "0300800C": [6, 39],
    "0300800D": [29], "05008030": [23, 24], "0300800E": [11], "05008060": []}))
(db.DATA_DIR / "hms-039-actions.json").write_text("{}")
for dev in ("31B", "039"):
    for lang in ("de", "en"):
        (db.DATA_DIR / f"hms-{dev}-{lang}.json").write_text(json.dumps({"hms": {"0300800A00010001": "x"}, "err": {"05004099": "The laser module is dirty"}}))
h = lambda code, state="pause", **k: hms.answers(E(code), "31BTEST", state, **k)
a = lambda code, state="pause", **k: hms.answers(E(code), "039TEST", state, **k)

ok("H2C: Bambu Lab's list", (h("0300-8013"), h("07FF-8007"), h("07FF-8011"), h("0500-8001")) == ([2], [7, 8], [4], [27, 5]))
ok("nothing to resume without a print", (h("0300-8013", "idle"), h("07FF-8007", "idle"), h("0500-8001", "finish")) == (["hide"], [7, 8], ["hide"]))
ok("buttons that only lead somewhere in Bambu Studio", h("0300-800B") == ["hide"] and h("0500-8060") == ["hide"])
ok("one that must not be closed", h("0300-800C") == [])
ok("the fire alarm is not switched off from afar", h("0300-800D") == ["hide"])
ok("a code that is not on the list, paused", h("0300-9999") == ["resume", "stop"])
ok("… and not paused", h("0300-9999", "running") == h("0300-9999", "idle") == ["close"])
ok("A1: loading filament", (a("07FF-8007"), a("07FF-8007", "idle"), a("0701-8004"), a("12FF-8007", "idle")) == (
    ["done", "retry", "stop"], ["done", "retry", "close"], ["retry", "stop"], ["done", "retry", "close"]))
ok("A1: paused by the user", a("0300-8013") == ["resume", "stop"])
ok("no error, no answer", hms.answers(0, "039TEST", "pause") == hms.answers(None, "039TEST", "pause") == hms.answers("x", "039TEST", "pause") == [])
ok("laser and cutting: at the printer only", h("0300-8013", two_d=True) == [] and h("0500-4099") == [])


def asked(model, code, state="PAUSE", **k):
    raw = {"A1": a1, "H2C": h2c}[model](gcode_state=state, print_error=E(code), job_id="77", subtask_id="88", **k)
    return printer(model, raw)


def said(key, err=None, **k) -> str:
    try:
        control.printer_ctl(type("R", (), {"state": None})(), {"printer": "p1", "action": "answer", "answer": key, "error": t.raw["print"]["print_error"] if err is None else err, **k})
    except (ValueError, InventoryError) as e:
        return str(e)
    return ""


def gone(code):
    return {"system": {"sequence_id": "0", "command": "uiop", "name": "print_error", "action": "close", "source": 1, "type": "dialog", "err": code}}


def answered(model, code, key, state="PAUSE"):
    """What goes to the printer in "print", when the error's window is closed after it as well."""
    global t
    t, sent = asked(model, code, state)
    t.command = sent.append
    why = said(key)
    return sent[0]["print"] if not why and len(sent) == 2 and sent[1] == gone(code.replace("-", "")) else (why, sent)


err = lambda c, code: {"command": c, "err": str(E(code)), "param": "reserve", "job_id": "77"}
ams = lambda w: {"command": "ams_control", "param": w}
for model, code, key, want in (
        ("H2C", "0300-8013", 2, err("resume", "0300-8013")), ("H2C", "07FF-8011", 4, err("resume", "07FF-8011")),
        ("H2C", "0500-8001", 27, err("ignore", "0500-8001")), ("H2C", "0500-8001", 5, err("stop", "0500-8001")),
        ("H2C", "07FF-8007", 7, ams("done")), ("H2C", "07FF-8007", 8, ams("resume")),
        ("H2C", "0500-8030", 23, {"command": "idle_ignore", "err": str(E("0500-8030")), "type": 0}), ("H2C", "0500-8030", 24, {"command": "refresh_nozzle"}),
        ("H2C", "0300-800E", 11, {"command": "clean_print_error", "subtask_id": "88", "print_error": E("0300-800E")}),
        ("A1", "07FF-8007", "done", ams("done")), ("A1", "0701-8004", "retry", ams("resume")),
        ("A1", "0300-8013", "resume", {"command": "resume", "param": ""}), ("A1", "0300-8013", "stop", {"command": "stop", "param": ""})):
    got = answered(model, code, key)
    ok(f"{model} {code} {key}", got == want, got)
got = answered("A1", "0300-9999", "close", "IDLE")
ok("closed", got == {"command": "clean_print_error", "subtask_id": "88", "print_error": E("0300-9999")}, got)
t, sent = asked("H2C", "0500-8060")
t.command = sent.append
ok("its window only", said("hide") == "" and sent == [gone("05008060")], sent)

# what must not go out
t, sent = asked("H2C", "0500-8001")
t.command = sent.append
ok("another error stands now", said(27, err=E("0300-8013")) == "The printer does not ask this any more")
ok("not an answer to this one", all(said(k) == "Invalid request" for k in (2, 7, 29, "stop", "resume", "close", "x", None, "27", [27], True)))
ok("no error number", said(27, err="1") != "" and said(27, err=0) != "" and said(27, err=True) != "" and not sent, sent)
ok("a double tap answers once", said(27) == "" and "already on it" in said(27) and "already on it" in said(5) and len(sent) == 2, sent)
t._answered = (t._answered[0], t._answered[1] - 60)
ok("later it may be answered again", said(27) == "" and len(sent) == 4)
t, sent = asked("H2C", "0500-8001")
t.request = lambda payload, wait=4: {"ok": False, "reason": "no", "serial": ""}
t.command = sent.append
ok("refused: said, and the error stays", "refused" in said(27) and "refused" in said(27) and not sent)
t, sent = asked("H2C", "0500-8001")
t.raw["print"]["fun"] = f"{int(t.raw['print']['fun'], 16) | 1 << 29:X}"
ok("without developer mode", said(27) != "" and not sent)

# in the card, at the message that stands for the error
t, sent = asked("A1", "0701-8004")
card = lambda: machines._printer_card("p1", t)["messages"]
m = card()
ok("the message takes the answers", [(x["ecode"], x["answers"], x["error"]) for x in m] == [("07018004", ["retry", "stop"], E("0701-8004"))], m)
t.raw["print"]["hms"] = [{"attr": 0x07010000, "code": 0x00018004}, {"attr": 0x03000100, "code": 0x00010001}]
m = card()
ok("said by a message as well: that one takes them", [x.get("answers") for x in m] == [["retry", "stop"], None], m)
t.raw["print"]["print_error"] = 0
ok("no error: nothing to answer", all("answers" not in x for x in card()))
settings.save({**settings.load(), "lan_control": False})
t.raw["print"]["print_error"] = E("0701-8004")
ok("not without advanced control", all("answers" not in x for x in card()))
settings.save({**settings.load(), "lan_control": True})

# the key of Home Assistant sends no answers
ok("Home Assistant", "answer" not in control.CTL_HA and "ams_option" not in control.CTL_HA)

done()
