"""Saying which spool hangs on the external holder while the printer prints from it (an A1 without an AMS, assigned late): nothing
was refilled there and no chip is read, so it is the usual question. An AMS slot keeps its own."""
from helper import Client, begin, done, mock_printer, new_spool, ok, tray

begin()
from filament_tool import bambu
from filament_tool.api import ams
from filament_tool.main import app

c = Client(app)
t = mock_printer("p1", {"print": {"ams": {"ams": [{"id": "0", "info": "1003", "tray": [tray(0, None, color="000000FF")] + [{"id": str(i)} for i in (1, 2, 3)]}], "tray_exist_bits": "1"},
                                  "vt_tray": {"id": "254", "tray_type": "PLA", "tray_color": "000000FF", "tray_info_idx": "GFA00"}}})
black, white = new_spool(15), new_spool(34)


def asked(slot, job):
    t.state.update(trays=bambu.ha_trays(t.raw), ams_known=True, job={"state": job})
    x = next(x for x in ams.view() if x["name"].startswith(slot))
    r = c.get(f"/api/ams/assign?entity={x['entity']}&printer=p1").json()
    return r["printing"], [s["id"] for s in r["spools"]]


ok("holder, idle", asked("External", "idle") == (False, [black, white]), asked("External", "idle"))
ok("holder, printing: the same", asked("External", "running") == (False, [black, white]), asked("External", "running"))
ok("AMS slot, printing: refilled", asked("AMS", "running")[0] is True, asked("AMS", "running"))
ok("AMS slot, idle", asked("AMS", "idle")[0] is False, asked("AMS", "idle"))
done()
