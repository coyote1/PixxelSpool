"""The camera of the X1 and H2 series for real: RTSP over TLS from a camera in the test. H.264 and H.265 come through, also with sound
beside them; what these printers never send is not unpacked (FFmpeg knows hundreds of formats, its security holes are mostly in those)."""
import time
import types
from helper import done, ok
from filament_tool import camera

if camera.av is None:
    ok("without PyAV: nothing to test", not camera.available())
    done()
import fake_rtsps

real, CFG = camera.av.open, {"id": "p1", "ip": "127.0.0.1", "code": "secret99", "serial": ""}


def watch(name: str, pictures: list, **k) -> tuple:
    """(status, pictures seen, error, what the camera was asked for)"""
    printer = fake_rtsps.Camera(name, pictures, **k)
    camera.av.open = lambda url, **o: real(url.replace(":322/", f":{printer.port}/"), **o)
    cam = camera.Camera(lambda: CFG, lambda: "smooth" if cam.seq < 3 else "off")
    cam._seen = time.time()
    try:
        cam._stream(CFG, "smooth")
    except Exception as e:
        return cam.status, cam.seq, str(e), printer.asked
    return cam.status, cam.seq, "", printer.asked


h264, h265, mpeg4 = (fake_rtsps.nals(c) for c in ("libx264", "libx265", "mpeg4"))
for name, pictures in (("H264", h264), ("H265", h265)):
    for audio in (False, True):
        got = watch(name, pictures, audio=audio)
        ok(f"{name}{' with sound' if audio else ''}: pictures come", got[0] == "on" and got[1] >= 3 and "PLAY" in got[3], got)
got = watch("MP4V-ES", mpeg4, payload=lambda at, data: data)
ok("another codec: no picture, an error", got[1] == 0 and got[2] and got[0] != "on" and "DESCRIBE" in got[3], got)


class Short(fake_rtsps.Camera):
    """Hangs up properly after its first picture."""

    def _play(self, c):
        fake_rtsps.time = types.SimpleNamespace(sleep=self.last)
        try:
            super()._play(c)
        except EOFError:
            c.unwrap()
        c.close()

    def last(self, _s):
        raise EOFError


printer = Short("H264", h264)
camera.av.open = lambda url, **o: real(url.replace(":322/", f":{printer.port}/"), **o)
cam, end = camera.Camera(lambda: CFG, lambda: "smooth"), time.time() + 2
while time.time() < end:
    cam.wait(cam.seq, .2)
n = printer.asked.count("PLAY")
ok("a camera that hangs up again and again is not asked anew without a break, and it is said",
   1 <= n <= 2 and "closed the camera connection" in cam.last_error, (n, cam.info()))
done()
