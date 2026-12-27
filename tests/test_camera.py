"""The camera of printers that send video: small and full pictures, only while someone watches, and no access code in an error."""
import asyncio, gc, io, time, types
from pathlib import Path
from helper import DATA, Client, begin, done, ok, printer
from filament_tool import bambu, camera, main

av = camera.av
if av is None:
    ok("without PyAV: says so", not camera.available())
    done()
FILE = DATA + "/video.mp4"
with av.open(FILE, "w") as f:
    v = f.add_stream("libx264", rate=10)
    v.width, v.height, v.pix_fmt = 320, 240, "yuv420p"
    for i in range(30):
        frame = av.VideoFrame(320, 240, "yuv420p")
        for p in frame.planes:
            p.update(bytes([i * 8 % 256]) * p.buffer_size)
        f.mux(v.encode(frame))
    f.mux(v.encode())
CFG = {"id": "p1", "ip": "192.0.2.1", "code": "secret99", "serial": ""}
asked = []
real_open = av.open


def fake_open(url, **k):
    asked.append(url)
    return real_open(FILE)


av.open = fake_open
cam = camera.Camera(lambda: CFG, lambda: "max")
cam._seen = cam._seen_hd = time.time()
cam._stream(CFG, "max")
size = lambda jpeg: next((f.width, f.height) for f in real_open(io.BytesIO(jpeg), format="mjpeg").decode(video=0))
ok("asks the printer", asked == ["rtsps://bblp:secret99@192.0.2.1:322/streaming/live/1"], asked)
ok("pictures come", cam.status == "on" and cam.seq >= 1 and cam.frame.startswith(b"\xff\xd8"), (cam.status, cam.seq))
ok("preview and full size", size(cam.frame) == (camera.WIDTH_MAX, 720) and size(cam.frame_hd) == (320, 240),
   (size(cam.frame), size(cam.frame_hd)))
cam = camera.Camera(lambda: CFG, lambda: "eco")
cam._seen = time.time() - camera.IDLE - 1
cam._stream(CFG, "eco")
ok("nobody watches: no picture", cam.seq == 0)


def broken(url, **k):
    raise OSError("cannot open " + url)


av.open = broken
camera.time = type("T", (), {"time": staticmethod(time.time), "sleep": staticmethod(lambda s: setattr(cam, "_seen", 0))})
cam = camera.Camera(lambda: CFG, lambda: "eco")
cam._seen = time.time()
cam._run()
ok("an error is told, without the access code", "cannot open" in cam.last_error and "secret99" not in cam.last_error,
   cam.last_error)
ok("switched off at the end", cam.status == "off" and cam.frame is None)

# the camera fails while someone looks: its last picture is no picture of now
from filament_tool.api import control
begin(camera="eco")
printer("p1")
bambu.get = lambda pid: CFG
cam, ends = control._cam("p1"), time.time() + 3
cam._stream = lambda cfg, mode: (setattr(cam, "frame", b"\xff\xd8old"), setattr(cam, "frame_hd", b"\xff\xd8old"), broken("x"))
camera.time = type("T", (), {"time": staticmethod(time.time), "sleep": staticmethod(lambda s: time.sleep(.05))})
cam.touch()
while cam.status != "error" and time.time() < ends:
    time.sleep(.01)
cam._stream = lambda cfg, mode: broken("x")
time.sleep(.2)
ok("the camera fails: no old picture for one of now", control._still("p1", .5) is None and cam.frame_hd is None and cam.last_error, cam.info())


# a page's stream: the browser says nothing when it ends, the server knows (camera.js asks every ten seconds)
cam._stream = lambda cfg, mode: time.sleep(.2)
req = types.SimpleNamespace()
control.access.still_allowed = lambda r: True
cam.wait = lambda seq, timeout=5, hd=False: (seq + 1, b"\xff\xd8x")
c = Client(main.app)
asks = lambda t: c.get(f"/api/camera?printer=p1&t={t}").json().get("open")


def watch(name: str, leave: int = 0) -> tuple:
    """What a page that shows this stream is told while it runs. leave: it goes away after so many pictures"""
    told, got, gone = [], [], asyncio.Event()

    async def receive():
        await gone.wait()
        return {"type": "http.disconnect"}

    async def send(m):
        if m.get("body"):
            got.append(m["body"])
            told.append((await asyncio.to_thread(asks, name), await asyncio.to_thread(asks, "78")))
            if len(got) == leave:
                gone.set()
                await asyncio.sleep(9)
            if not leave:       # signed out: the server ends it
                control.access.still_allowed = lambda r: False
                control.time = types.SimpleNamespace(time=lambda: time.time() + 9, sleep=time.sleep)

    async def run():
        await control.camera_stream(req, "p1", t=name)({"type": "http"}, receive, send)
        return got, told, await asyncio.to_thread(asks, name)       # before the end of the loop tidies up
    return asyncio.run(run())


gc.disable()
got, told, still = watch("76", leave=2)
ok("the stream runs, one of before a restart does not", len(got) == 2 and set(told) == {(True, False)}, told)
ok("the viewer is gone: no longer counted, whenever Python tidies up", still is False)
got, told, still = watch("77")
ok("ended by the server: the page is told", got and still is False, len(got))
page = (Path(control.__file__).parents[1] / "static" / "js" / "camera.js").read_text(encoding="utf-8")
ok("the page asks and starts it again", "api/camera?t=" in page and "c?.open === false" in page)
css = (Path(control.__file__).parents[1] / "static" / "css" / "sidecards.css").read_text(encoding="utf-8")
rule = next(x for x in css.splitlines() if x.startswith(".printer .pcam > .sub {"))
ok("why there is no picture does not stick to the edge of the card", "padding: 14px" in rule and "text-align: center" in rule, rule)
done()
