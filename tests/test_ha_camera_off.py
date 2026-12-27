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

# a picture that runs ends soon after that is taken away
class Cam:
    status, n = "on", 0
    def wait(self, seq, timeout=5, hd=False):
        self.n += 1
        return self.n, b"jpg"
from starlette.requests import Request
from filament_tool import bambu
control._cam, bambu.get, now = (lambda pid: Cam()), (lambda pid: {"on": True}), [1000.0]
control.time = type("T", (), {"time": staticmethod(lambda: now[0]), "monotonic": staticmethod(lambda: now[0])})
settings.save({"ha_off": [], "camera": "max"})
def stream(headers):
    r = control.camera_stream(Request({"type": "http", "path": "/api/camera/stream", "headers": headers, "query_string": b"", "client": ("192.0.2.5", 1), "method": "GET"}), "")
    return r.body_iterator
import asyncio
def pictures(it, n):
    async def go():
        got = 0
        async for _ in it:
            got += 1; now[0] += 1
            if got == n: break
        return got
    return asyncio.run(go())
key = [(b"authorization", H["Authorization"].encode())]
ok("goes on while allowed", pictures(stream(key), 20) == 20)
it = stream(key); settings.save({"ha_off": ["camera"]})
ok("camera switched off for Home Assistant: ends", pictures(it, 50) < 6)
settings.save({"ha_off": []}); it = stream([])
from filament_tool import auth
auth.set_password("test-1234-only")
ok("a password was set: the page without a login gets nothing more", pictures(it, 50) < 6)
done()
