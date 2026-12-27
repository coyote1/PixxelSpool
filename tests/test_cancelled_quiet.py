"""Cancelled by the user: no "Printer error 0300_400C: The task was canceled." in the bell and on the phone, as on the printer's
card. A real error at the same moment is told all the same."""
from helper import begin, clear, done, notes, ok, printer, step, tray, unit, watcher
from filament_tool import hms, notices

begin()
hms._texts = lambda dev, lang: {"hms": {"0300010000010001": "The heatbed temperature is abnormal."}, "err": {"0300400C": "The task was canceled.", "0500400E": "Job was cancelled."}}
ERR = [{"attr": 0x03000100, "code": 0x00010001}]
errors = lambda: [n for n in notes() if "Printer error" in str(n)]


def cancelled(code, **more):
    clear()
    p, w = printer(), watcher()
    step(p, w, gcode_state="IDLE", mc_percent=0, hms=[], print_error=0, ams=unit(tray(0)))
    step(p, w, gcode_state="RUNNING", mc_percent=40, total_layer_num=90)
    step(p, w, gcode_state="FAILED", mc_percent=40, print_error=code, **more)
    step(p, w)
    return p, w


for code in (0x0300400C, 0x0500400E):
    cancelled(code)
    ok(f"{code:08X}: no error", not errors(), notes())
    ok(f"{code:08X}: the print itself is told", len(notes()) >= 1, notes())
cancelled(0x0300400C, hms=ERR)
ok("a real error with it stays, alone", len(errors()) == 1 and "heatbed" in str(errors()), errors())
cancelled(0x03008003)
ok("another print error stays", len(errors()) == 1, errors())

p, w = cancelled(0x0300400C)        # the printer goes on saying it into the next print
clear()
step(p, w, gcode_state="RUNNING", mc_percent=5, task_id="77", subtask_id="77")
step(p, w, gcode_state="PAUSE", mc_percent=6)
ok("a pause is told although the old code still stands", [n for n in notes() if "paused" in str(n)], notes())
ok("one source for the card and the messages", hms.CANCELLED <= notices.silent("p1"))

done()
