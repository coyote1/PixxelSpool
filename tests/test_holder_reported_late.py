"""PixxelSpool begins anew while a printer with two external holders prints, and the first report names only one of them: the print stays
with the holder it runs from. It was booked on the spool of the other one."""
import time
from helper import begin, clear, done, new_spool, ok, print_file, printer, prints, put_in, step, tray, used, watcher
from filament_tool import bambu, printerfiles

begin()
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "code": "12345678", "on": True}
printerfiles.download_print_file = lambda *a, **k: print_file([(1, "PLA", "FF0000", 50)])
TWO = {"extruder": {"info": [{"id": 0, "snow": 65279}, {"id": 1, "snow": 65279}]}}
BOTH = [tray(254, color="00FF00FF"), tray(255)]
for number, slot in ((254, "External spool"), (65024, "External spool"), (255, "External spool 2"), (65280, "External spool 2")):
    for first in BOTH:
        clear()
        p, w = printer(), watcher()
        p._fetch_weights = lambda jb, p=p: bambu.BambuThread._fetch_weights(p, jb)
        step(p, w, gcode_state="IDLE", ams={"ams": []}, vir_slot=BOTH, device=TWO)
        s = {n: new_spool(remain_pct=100) for n in ("External spool", "External spool 2")}
        for n, i in s.items():
            put_in(n, i)
        p.raw, p._jstate, p._sig = {}, "", None       # as after a start of PixxelSpool
        step(p, w, gcode_state="RUNNING", mc_percent=40, subtask_id="5", subtask_name="x", mapping=[number], ams={"ams": []}, vir_slot=[first], device=TWO)
        end = time.time() + 5
        while not p.state.get("weights") and time.time() < end:
            time.sleep(.02)
        ok(f"{number}, {first['id']} reported first: read for {slot}", p.state.get("weights") == {slot: 50}, p.state.get("weights"))
        step(p, w, gcode_state="RUNNING", mc_percent=60, vir_slot=BOTH)
        step(p, w, gcode_state="FINISH", mc_percent=100)
        got = [[g for _, g in used(x)] for x in prints()]
        ok("... and booked once", got == [[50]] and p.state.get("weights") == {slot: 50}, prints())
done()
