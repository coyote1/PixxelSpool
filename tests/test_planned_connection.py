"""Planned prints when something gets in between: the connection is lost, the printer shows an error, somebody prints or calibrates meanwhile."""
from types import SimpleNamespace as NS
from helper import done, ok
from plans import FILE, add, by_hand, fresh, go, machine, notes, plan, planned, row, tray, why
from filament_tool import bambu, logic, printerfiles, scales
from filament_tool.api import control, printfiles, queue


def lost():
    fresh()
    t = machine()
    q = plan()
    go()
    ok("sent", len(t.sent) == 1 and row(q) is None)
    t.state["status"] = "error"
    t.fresh = False
    control.start_pending["p2"]["at"] -= 100
    planned.tick()
    ok("connection lost: nothing decided", row(q) is None and not why(), (row(q), why()))
    t.state["status"] = "connected"
    t.fresh = True
    t.raw["print"].update(gcode_state="RUNNING", task_id="101", subtask_id="101")
    planned.tick()
    ok("back and printing: no copy back, no notice", row(q) is None and not why() and not control.starting("p2"), (row(q), why()))
    fresh()
    t = machine()
    q = plan()
    go()
    t.state["status"] = "error"
    control.start_pending["p2"]["at"] -= 100
    planned.tick()
    t.state["status"] = "connected"
    planned.tick()
    ok("just back: waits for its answer", row(q) is None and control.starting("p2"))
    if "p2" in control.start_pending:
        control.start_pending["p2"]["at"] -= 20
    planned.tick()
    ok("back, never began: copy back and said", row(q) and why() == "The printer did not begin to print", (row(q), why()))
    fresh()
    t = machine(task_id="0", subtask_id="0", gcode_file="x.gcode.3mf")
    q = plan()
    go()
    ok("no id", planned.mark("p2").startswith("local:") and len(t.sent) == 1, (planned.mark("p2"), notes()))
    t.fresh = False
    planned.tick()
    t.fresh = True
    control.start_pending["p2"]["at"] -= 100
    planned.tick()
    ok("cannot be told: not printed twice, asks to look", row(q) is None and any("Connection lost" in n[0] for n in notes()),
       (row(q), notes()))


def holder():
    fresh()
    t = machine(ams={"ams": [], "tray_now": "255"}, vt_tray=tray("254"))
    nm = bambu.ha_trays(t.raw)[0]["name"]
    a, b = scales.wireless_reader.entries, scales.holder_empty
    try:
        plan()
        scales.wireless_reader.entries = lambda: [{"id": "w1", "at": {"printer": "p2", "slot": nm}}]
        scales.holder_empty = lambda r: True
        go()
        ok("empty holder: no start", not t.sent and why() == planned.NO_MATCH, why())
        scales.holder_empty = lambda r: False
        plan()
        go()
        ok("something hangs there: starts", len(t.sent) == 1, notes())
    finally:
        scales.wireless_reader.entries, scales.holder_empty = a, b


def error():
    fresh()
    t = machine(print_error=0x05004004)
    q = plan()
    go()
    ok("error on the printer: no start", not t.sent and row(q) and why() == "The printer shows an error", why())
    fresh()
    t = machine(print_error=0x0300400C)
    q = plan()
    go()
    ok("only cancelled: starts", len(t.sent) == 1, why())
    fresh()
    t = machine()
    q = plan()
    def up(*a, **k):
        t.raw["print"]["print_error"] = 0x05004004
        return "/x.gcode.3mf"
    printerfiles.upload_print_file = up
    go()
    ok("error while the file is on its way", not t.sent and why() == "The printer shows an error" and row(q)["done"] == 0, why())
    fresh()
    t = machine(print_error=0x05004004)
    q = add()
    queue.start_next("p2")
    ok("by hand it starts as before", len(t.sent) == 1)


def meanwhile():
    """While the file is on its way somebody changes the spool or the nozzle."""
    for n, ch in (("spool", lambda t: t.raw["print"]["ams"]["ams"][0]["tray"][0].update(tray_color="112233FF")),
                  ("spool taken out", lambda t: t.raw["print"]["ams"].update(ams=[{"id": "0", "tray": [{"id": "0"}]}])),
                  ("nozzle", lambda t: t.raw["print"].update(nozzle_diameter="0.6"))):
        fresh()
        t = machine(nozzle_diameter="0.4")
        q = plan()
        fits = printfiles._noz_fits
        printfiles._noz_fits = lambda m, t: t.raw["print"]["nozzle_diameter"] == "0.4"
        def up(*a, **k):
            ch(t)
            return "/x.gcode.3mf"
        printerfiles.upload_print_file = up
        go()
        printfiles._noz_fits = fits
        ok("changed meanwhile: " + n, not t.sent and row(q) and (why().startswith("Sliced for") if n == "nozzle" else why() == planned.NO_MATCH), (len(t.sent), why()))


def restarted():
    """The connection ends right after the start command."""
    fresh()
    t = machine()
    q = plan()
    go()
    t.fresh = False
    planned.tick()
    t.fresh = True
    t.raw["print"].update(gcode_state="IDLE", task_id="", subtask_id="", subtask_name="")
    planned.tick()
    ok("the printer was off meanwhile: not taken as printed", any("Connection lost" in n[0] for n in notes()) and not control.starting("p2"), notes())
    fresh()
    t = machine(task_id="0", subtask_id="0", gcode_file="x.gcode.3mf")
    q = plan()
    go()
    t._mqtt = object()      # lost and back before anybody looked
    control.start_pending["p2"]["at"] -= 100
    planned.tick()
    ok("back: it gets time to say what it does", control.starting("p2") and row(q) is None)
    control.start_pending["p2"]["at"] -= 20
    planned.tick()
    ok("cannot be told: not printed twice", row(q) is None and any("Connection lost" in n[0] for n in notes()), notes())


def between():
    for n, ch in (("another task", lambda t: t.raw["print"].update(task_id="200", subtask_id="200")),
                  ("same file again", lambda t: setattr(t, "print_no", t.print_no + 1)),
                  ("new connection", lambda t: setattr(t, "_mqtt", object()))):
        fresh()
        t = machine()
        q = plan()
        def up(*a, **k):
            ch(t)
            return "/x.gcode.3mf"
        printerfiles.upload_print_file = up
        go()
        ok("printed meanwhile: " + n, not t.sent and row(q) and why() == planned.NOT_CLEAR, (len(t.sent), why()))
    fresh()
    t = machine()
    q = plan()
    def up(*a, **k):
        t.fresh = False
        return "/x.gcode.3mf"
    printerfiles.upload_print_file = up
    go()
    ok("connection lost meanwhile", not t.sent and why() == "Printer is not connected", why())
    ok("nothing left locked", not printfiles.reprinting and not printfiles.sending_q)


def calib():
    fresh()
    t = machine()
    q = plan()
    seen = []
    def ctl(act, a):
        go()
        seen.append(len(t.sent))
        return {"ok": True, "reason": ""}
    t.control = ctl
    r = NS(state=NS())
    control.printer_ctl(r, {"printer": "p2", "action": "calibrate", "steps": ["bed"]})
    ok("calibration being sent: no print", seen == [0] and row(q), seen)
    ok("marked", control.start_pending["p2"].get("calibration"))
    fresh()
    t = machine()
    t.control = lambda act, a: {"ok": False, "reason": "no"}
    try:
        control.printer_ctl(r, {"printer": "p2", "action": "calibrate", "steps": ["bed"]})
        ok("refused", False)
    except Exception:
        ok("refused: mark taken back", "p2" not in control.start_pending)
    fresh()
    t = machine()
    q = plan()
    got = []
    def up(*a, **k):
        try:
            control.printer_ctl(r, {"printer": "p2", "action": "calibrate", "steps": ["bed"]})
        except logic.InventoryError as e:
            got.append(str(e))
        return "/x.gcode.3mf"
    printerfiles.upload_print_file = up
    go()
    ok("no calibration while a file is on its way", got and not t.cmd and len(t.sent) == 1, (got, t.cmd))


def removed():
    fresh()
    t = machine()
    q = plan()
    def up(*a, **k):
        queue.queue_remove(q)
        return "/x.gcode.3mf"
    printerfiles.upload_print_file = up
    go()
    ok("removed while sending: no print", not t.sent and why() == "No longer in the queue", (len(t.sent), why()))
    fresh()
    t = machine()
    q = add()
    printerfiles.upload_print_file = up
    try:
        queue.start_next("p2")
    except logic.InventoryError:
        pass
    ok("the same for the button", not t.sent)
    fresh()
    t = machine()
    try:
        by_hand(99999)
        got = ""
    except logic.InventoryError as e:
        got = str(e)
    ok("by hand from the window of an entry that is gone: does not start", not t.sent and got == "No longer in the queue", got)
    by_hand(None)
    ok("without the queue: prints", len(t.sent) == 1)
    fresh()
    t = machine()
    try:
        printfiles.send_print(FILE, {"printer": "p2", "plate": 1, "slots": {"1": 0}, "mark": "before"})
    except logic.InventoryError as e:
        ok("“empty” was said before the last print: does not start", str(e) == planned.NOT_CLEAR and not t.sent, e)
    else:
        ok("“empty” was said before the last print: does not start", False)


def atonce():
    fresh()
    t = machine()
    q = plan()
    def st(*a):
        t.sent.append(a)
        t.raw["print"]["gcode_state"] = "FAILED"
        control.queue_tried("p2", False)
        return {"ok": True, "reason": ""}
    t.start_print = st
    go()
    planned.tick()
    ok("fails at once: copy back", row(q) and row(q)["done"] == 0, row(q))
    ok("nothing old kept", "p2" not in control.sent_entry, control.sent_entry)
    fresh()
    t = machine()
    q = plan(copies=2)
    t.start_print = lambda *a: {"ok": False, "reason": "no"}
    go()
    ok("refused: both copies wait", row(q)["done"] == 0 and row(q)["copies"] == 2 and not control.sent_entry and why(), row(q))
    fresh()
    t = machine()
    q = plan(now=False)
    t.start_print = lambda *a: {"ok": False, "reason": "no"}
    try:
        by_hand(q)
    except Exception:
        pass
    ok("refused by hand: a planned one keeps its time", row(q) and row(q)["start_at"], row(q))


for f in (lost, holder, error, meanwhile, restarted, between, calib, removed, atonce):
    f()

done()
