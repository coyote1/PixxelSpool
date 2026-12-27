"""“Put into the AMS”: a spool is assigned to a slot by hand, or waits until something lies there."""
from helper import begin, clear, done, new_spool, ok, printer, refused, spool, step, tray, unit, watcher
from filament_tool import bambu
from filament_tool.api import ams, ams as ams_api

begin()


def bind(s, i, **k):
    return ams_api.spool_into_slot(i, {"entity": next(t for t in ams.view() if t["name"] == s)["entity"], "printer": "t1", **k})


def kind(u, m=""):
    return bambu.unit_kind(u, m)


ok("types", [kind({"id": "0", "info": "1001", "temp": "25", "humidity_raw": "30"}), kind({"id": "0", "info": "1003"}),
             kind({"id": "0", "info": "0002"}, "A1"), kind({"id": "128", "info": "2004"}), kind({"id": "0"}, "A1 mini"),
             kind({"id": "1", "temp": "25", "humidity_raw": "30", "dry_setting": {}}),
             kind({"id": "1", "temp": "25", "humidity_raw": "30", "info": "zz"})] == ["ams", "pro", "lite", "ht", "lite", "pro",
        "ams"])
empty_from = lambda n: [{"id": str(i)} for i in range(n, 4)]
clear()
p, w = printer(), watcher()
a = new_spool(tray_uid="NFC-1", remain_pct=60)
b = new_spool(remain_pct=80)
c = new_spool(tray_uid="AB" * 16)
step(p, w, gcode_state="IDLE", ams=unit(tray(0), *empty_from(1), bits="1"), vt_tray=tray(254))
v = ams_api.spool_slots(a)
ok("list", not v["chip"] and v["waiting"] == 0 and any(t["name"].startswith("External") for t in v["trays"])
   and all("against" in t for t in v["trays"]))
ok("chip", ams_api.spool_slots(c)["chip"])
r = bind("AMS 1 · Slot 1", a)
ok("lies there already: assigned at once", r["spool"]["ams_slot"] == "AMS 1 · Slot 1")
ok("same again", bind("AMS 1 · Slot 1", a)["spool"]["id"] == a)
r = bind("AMS 1 · Slot 3", b)
ok("empty slot: waits", r.get("seconds") == 300 and ams_api.spool_slots(b)["waiting"] > 290 and spool(b)["ams_slot"] is None)
step(p, w, ams=unit(tray(0), {"id": "1"}, {"id": "2"}, tray(3), bits="9"))
ok("came into another slot", spool(b)["ams_slot"] == "AMS 1 · Slot 4" and ams_api.spool_slots(b)["waiting"] == 0)
d = new_spool(remain_pct=50)
bind("AMS 1 · Slot 2", d)
ams_api.spool_into_slot_stop(d)
step(p, w, ams=unit(tray(0), tray(1), {"id": "2"}, tray(3), bits="b"))
ok("cancelled: stays", spool(d)["ams_slot"] is None)
r = bind("AMS 1 · Slot 4", d)
ok("slot of another spool: waits, it stays", r.get("seconds") and spool(b)["ams_slot"] == "AMS 1 · Slot 4")
step(p, w, ams=unit(tray(0), tray(1), {"id": "2"}, {"id": "3"}, bits="3"))
step(p, w, ams=unit(tray(0), tray(1), {"id": "2"}, tray(3), bits="b"))
ok("swapped", spool(d)["ams_slot"] == "AMS 1 · Slot 4" and spool(b)["ams_slot"] is None)
ext = next(t["name"] for t in ams.view() if t["name"].startswith("External"))
e = new_spool(remain_pct=90)
f = new_spool(remain_pct=90)
bind(ext, e)
r = bind(ext, f)
ok("external holder: the old one goes back", spool(f)["ams_slot"] == ext and spool(e)["status"] == "stored"
   and spool(e)["ams_slot"] is None)
r = bind("AMS 1 · Slot 2", f)
ok("from the holder into the AMS", spool(f)["ams_slot"] == "AMS 1 · Slot 2")
bind(ext, f)
r = bind("AMS 1 · Slot 3", f)
ok("holder, then waits for the AMS", r.get("seconds") and spool(f)["ams_slot"] is None)
step(p, w, ams=unit(tray(0), tray(1), tray(2), tray(3), bits="f"))
ok("and is in", spool(f)["ams_slot"] == "AMS 1 · Slot 3")
r = bind("AMS 1 · Slot 2", c)
ok("a Bambu spool where one without a chip lies: assigned all the same", spool(c)["ams_slot"] == "AMS 1 · Slot 2", (r, spool(c)))
g = new_spool(status="empty")
ok("empty refused", refused(bind, "AMS 1 · Slot 1", g))

done()
