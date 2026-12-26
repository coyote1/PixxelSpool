"""Two printers: what one of them reports cannot be drawn. The card of the other one stays, its own says so, and its prints are
still booked (that does not depend on the card)."""
import copy
from helper import Client, begin, done, ok
from printer_reports import SERIAL, a1
from filament_tool import bambu, live
from filament_tool.api import machines, signin
from filament_tool.main import app

begin(lan_control=True)
signin.password_needed = lambda *a: False
bambu.printers = lambda: [{"id": p, "name": p, "ip": "127.0.0.1", "serial": "", "on": True} for p in ("p1", "p2")]
bambu.get = lambda pid: next((p for p in bambu.printers() if p["id"] == pid), None)
live.ha = None
for pid in ("p1", "p2"):
    t = live.printers[pid] = bambu.BambuThread(pid, machines._bambu_changed)
    t._serial, t.state, t.fresh = SERIAL["A1"], {"status": "connected", "detail": ""}, True
    t.raw = {"print": copy.deepcopy(a1(gcode_state="RUNNING"))}
c = Client(app)
cards = lambda: c.get("/api/printer").json()["printers"]
ok("both are shown", [x["connected"] for x in cards()] == [True, True], cards())
was = machines._printer_card
for err in (TypeError, ValueError, KeyError, IndexError, AttributeError, OverflowError):
    def card(pid, t):
        if pid == "p1":
            raise err("odd")
        return was(pid, t)
    machines._printer_card = card
    a, b = cards()
    ok(f"{err.__name__}: only its own card says so", (a["id"], a["connected"], a["detail"], b["connected"]) == ("p1", False, machines.UNCLEAR, True), (a, b))
machines._printer_card = was
ok("and it is back", [x["connected"] for x in cards()] == [True, True])
done()
