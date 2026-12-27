"""Reading the hotends of an H2C rack: how far it is, and when the printer is not asked."""
import copy, threading
from helper import done, ok
from filament_tool import bambu

IDLE = {"ams_status": 0, "upgrade_state": {"dis_state": 0}, "device": {"holder": {"stat": 0},
                                                                       "nozzle": {"state": 0, "info": [{"id": 0}, {"id": 18}]}}}


def read(change=lambda p: None):
    p = copy.deepcopy(IDLE)
    change(p)
    return bambu.hotend_read(p)


ok("ready", read() == {"ok": True, "n": 0, "of": 0}, read())
ok("rack moves", read(lambda p: p["device"]["holder"].update(stat=12))["ok"] is False)
ok("reads the second of six", read(lambda p: p["device"]["nozzle"].update(state=2 << 8 | 6 << 4 | 1)) == {"ok": False, "n": 2,
        "of": 6})
ok("AMS busy", not read(lambda p: p.update(ams_status=1 << 8 | 3))["ok"])
ok("firmware update", not read(lambda p: p["upgrade_state"].update(dis_state=2))["ok"])
ok("rack empty", not read(lambda p: p["device"]["nozzle"].update(info=[{"id": 1}]))["ok"])
ok("printer without a rack",
   bambu.hotend_read({}) is None and bambu.hotend_read({"device": {"nozzle": {"info": [{"id": 0}]}}}) is None)
t = object.__new__(bambu.BambuThread)
t._lock, t._rack_until = threading.Lock(), 0.0
t.raw = {"print": copy.deepcopy(IDLE)}
t._serial = ""
sent = []
t.request = lambda b, *a: sent.append(b) or {"ok": True}
t.control("hotends", {})
ok("command", sent == [{"print": {"command": "holder_nozzle_refresh", "id": 255, "mode": 1}}], sent)
t.raw["print"]["device"]["holder"]["stat"] = 3
try:
    t.control("hotends", {})
    why = ""
except ValueError as e:
    why = str(e)
ok("not while the rack is busy", "busy or empty" in why and len(sent) == 1, (why, sent))

done()
