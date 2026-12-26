"""A Bambu spool on the external holder, marked as empty by mistake: "Undo" puts it back there. Nothing reads its tag on that
holder, so it stays assigned by hand and the next report of the printer does not take it off again."""
from helper import Client, begin, done, mock_printer, new_spool, ok, spool

begin()
from filament_tool import bambu, db, homeassistant
from filament_tool.api import ams
from filament_tool.main import app

c, HOLDER = Client(app), "External spool"
t = mock_printer("p1", {"print": {"ams": {"ams": []}, "vt_tray": {"id": "254", "tray_type": "PLA", "tray_color": "FF0000FF", "tray_info_idx": "GFA00"}}})


def report():
    t.state.update(trays=bambu.ha_trays(t.raw), ams_known=True)
    with db.session(write=True) as conn:
        homeassistant.apply(conn, t.state["trays"], "p1")


report()
i = new_spool(tray_uid="AB" * 16)
r = c.post("/api/ams/assign", json={"entity": ams.view()[0]["entity"], "printer": "p1", "spool_id": i})
report()
ok("on the holder", r.status_code == 200 and spool(i)["ams_slot"] == HOLDER, (r.text[:200], spool(i)))
c.post(f"/api/spools/{i}/empty")
report()
ok("marked as empty", spool(i)["status"] == "empty" and spool(i)["ams_slot"] is None, spool(i))
c.post(f"/api/spools/{i}/return")
report()
ok("undone: there again", (spool(i)["status"], spool(i)["ams_slot"], spool(i)["needs_return"]) == ("in_use", HOLDER, 0), spool(i))
done()
