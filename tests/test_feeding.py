"""Filament loaded or unloaded without a print (ams_status, reported by an H2C and older models): the card says what happens
and from which slot. While printing, and once it is done, it says nothing."""
from helper import begin, done, ok, printer, report
from filament_tool import bambu

begin()
NONE = 65279


def h2(sub, snow, star, state="FINISH", main=1, cur=0, other=(NONE, NONE)):
    info = [{"id": 0, "snow": snow, "star": star}, {"id": 1, "snow": other[0], "star": other[1]}]
    return bambu.feeding({"gcode_state": state, "ams_status": main << 8 | sub, "device": {"extruder": {"info": info, "state": 2 | cur << 4}}})


f = h2(7, 2, 2)       # as an H2C reported it on 26 December
ok("loading, the nozzle is flushed", f and f["load"] and f["slot"] == "AMS 1 · Slot 3" and f["step"] == "The nozzle is flushed", f)
ok("done: nothing", h2(0, 2, 2, main=3) is None)
ok("nothing to do: nothing", h2(0, NONE, NONE, main=0) is None)
f = h2(4, 2, NONE)
ok("unloading names the slot it goes back to", f and not f["load"] and f["slot"] == "AMS 1 · Slot 3", f)
# a whole unloading as an H2C reported it on 27 December: the target is 255, not a slot and not the external holder
said = [h2(sub, 2, 255) for sub in (2, 9, 3, 4)] + [h2(4, 65535, 255), h2(0, 65535, 255, main=0)]
ok("unloading is never called loading", all(not x["load"] for x in said[:5]) and said[5] is None, said)
ok("it names AMS slot 3, not the external spool", all(x["slot"] == "AMS 1 · Slot 3" for x in said[:4]) and said[4]["slot"] == "", said)
ok("each step has its words", [x["step"] for x in said[:4]] == ["The nozzle heats up", "The nozzle heats up", "The filament is cut", "The filament is pulled back"], said)
f = h2(4, NONE, NONE)
ok("unloading, already out of the nozzle", f and not f["load"] and f["slot"] == "", f)
f = h2(5, NONE, NONE, other=(NONE, 1))
ok("the other nozzle loads", f and f["load"] and f["slot"] == "AMS 1 · Slot 2", f)
f = h2(4, NONE, NONE, other=(1, 1))
ok("the other nozzle is loaded already, this one unloads", f and not f["load"], f)
f = h2(2, NONE, 65280)
ok("from the external holder", f and f["load"] and f["slot"].startswith("External spool"), f)
ok("a change while printing belongs to the print", h2(5, NONE, 1, state="RUNNING") is None)
old = lambda tar, now: bambu.feeding({"gcode_state": "IDLE", "ams_status": "261", "ams": {"tray_tar": tar, "tray_now": now}})
ok("one nozzle: loading", old("1", "255")["load"] and old("1", "255")["slot"] == "AMS 1 · Slot 2", old("1", "255"))
ok("one nozzle: unloading", not old("255", "1")["load"] and old("255", "1")["slot"] == "AMS 1 · Slot 2", old("255", "1"))
ok("one nozzle: the external spool", old("254", "255")["slot"].startswith("External spool"), old("254", "255"))
ok("garbage", bambu.feeding({"ams_status": "x"}) is None and bambu.feeding({"ams_status": 261, "ams": None, "device": {"extruder": {"info": [None]}}}) is not None)

p = printer("p1")
report(p, gcode_state="IDLE", ams_status=263, ams={"tray_tar": "2", "tray_now": "2"})
view = bambu.printer_view(p.snapshot(), "p1")
ok("its state in words, and it stays ready for what else looks at its state", view["state_text"] == "Loading filament" and view["state"] == "idle", view["state_text"])
done()
