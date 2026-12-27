"""A backup from before a spool went into the AMS is restored: the next report of the printer puts it there again, also when
nothing changed on the printer."""
from helper import Client, begin, done, new_spool, ok, printer, report, spool, tray, unit, watcher

begin()
from filament_tool import db
from filament_tool.main import app

c, UUID = Client(app), "AB" * 16
p = printer("p1")
watcher()
state = dict(gcode_state="IDLE", ams=unit(tray(0, UUID), bits="1"))
i = new_spool(tray_uid=UUID)
name = db.backup("test", series=False).relative_to(db.DATA_DIR)
report(p, **state)
ok("in the AMS", spool(i)["ams_slot"] == "AMS 1 · Slot 1", spool(i))
r = c.post("/api/backups/restore", json={"name": str(name)})
ok("restored: as before", r.status_code == 200 and spool(i)["ams_slot"] is None, (r.text[:200], spool(i)))
report(p, **state)
ok("the same report again: in the AMS", spool(i)["ams_slot"] == "AMS 1 · Slot 1", spool(i))
done()
