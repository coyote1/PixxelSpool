"""The camera of printers that send video: small and full pictures, only while someone watches, and no access code in an error."""
import asyncio, io, time, types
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
shown = control.camera_stream(req, "p1", t="77").body_iterator
pull = lambda: asyncio.run(shown.__anext__())
ok("its first picture is there", b"\xff\xd8x" in pull())
ok("the stream runs", c.get("/api/camera?printer=p1&t=77").json().get("open") is True)
ok("one of before a restart does not", c.get("/api/camera?printer=p1&t=78").json().get("open") is False)
control.access.still_allowed = lambda r: False
control.time = types.SimpleNamespace(time=lambda: time.time() + 9, sleep=time.sleep)
try:
    pull()
except StopAsyncIteration:
    pass
ok("it ended: the page is told", c.get("/api/camera?printer=p1&t=77").json().get("open") is False and not control._streams[0], control._streams)
page = (Path(control.__file__).parents[1] / "static" / "js" / "camera.js").read_text(encoding="utf-8")
ok("the page asks and starts it again", "api/camera?t=" in page and "c?.open === false" in page)
done()
