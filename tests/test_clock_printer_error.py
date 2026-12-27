"""An error that stopped the print on the pixel clock: also with the messages of the printer switched off for the phone. It is told
under "prints" then (watcher.py), and the clock said only PAUSE, without its red light."""
from helper import Clock, begin, done, ok, printer, step, tray, unit, watcher
from filament_tool import clocks, hms, push, wireless_reader
from filament_tool import watcher as W

begin()
hms._texts = lambda dev, lang: {"hms": {}, "err": {"07008003": "Failed to feed the filament."}}
r = wireless_reader.entry(wireless_reader.add_display("Clock", host="clock.test", via="ng")["id"])
for n, off in enumerate(((), ("printer",))):
    push.set_kinds([k for k in push.KINDS if k not in off])
    W.time = Clock()
    p, w = printer(), watcher()
    step(p, w, gcode_state="IDLE", mc_percent=0, print_error=0, ams=unit(tray(0)))
    for state, pct, err in (("RUNNING", 5, 0), ("RUNNING", 45, 0), ("PAUSE", 45, 0x07008003)):
        step(p, w, gcode_state=state, mc_percent=pct, layer_num=pct, total_layer_num=100, print_error=err, subtask_name="Vase", task_id=str(7 + n), subtask_id=str(7 + n))
    got = [m["view"] for m in clocks._state(r["id"])["msgs"] if m["what"] == "attention"]
    ok(f"switched off: {off}: what is wrong, in words", [(v["k"], v["t"]) for v in got] == [("error", "Failed to feed the filament")], got)
    clocks._look_notes()
    ok("and its light", clocks.answer(r)["lights"][1] is True, clocks.answer(r))
    clocks._drop(r["id"], lambda m: True)
    from filament_tool import notices
    notices.clear()
    clocks._notes_at = 0
    clocks._look_notes()
done()
