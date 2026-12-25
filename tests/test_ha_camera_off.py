"""Camera and picture of the print switched off for Home Assistant: its key does not get them either, the page still does."""
from helper import Client, begin, done, ok
from filament_tool import halink, main, settings
from filament_tool.api import control

begin()
control._still = lambda pid: b"jpg"
c = Client(main.app)
H = {"Authorization": "Bearer " + halink.pair(halink.new_code()["code"])["key"]}
PATHS = {"/api/camera/snapshot": "camera", "/api/camera/stream": "camera", "/api/ha/picture": "print_picture"}
get = lambda p, **k: c.get(p, **k)
for off in ([], ["camera"], ["print_picture"], ["camera", "print_picture"]):
    settings.save({"ha_off": off})
    for p, what in PATHS.items():
        r = get(p, headers=H)
        ok(f"{p} without {off}", (r.status_code == 403) == (what in off), (r.status_code, r.text))
        ok(f"{p}: says why", what not in off or "switched off in PixxelSpool" in r.json()["error"], r.text)
        ok(f"{p}: the page is not affected", get(p).status_code != 403, get(p).text)
    ok("the state still comes", c.get("/api/ha/state", headers=H).status_code == 200)
done()
