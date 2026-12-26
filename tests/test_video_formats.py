"""Timelapse videos come from the SD card of a printer: only what printers write is unpacked (MJPEG in AVI, H.264 in MP4). FFmpeg knows
hundreds of formats more, and its security holes are mostly in those."""
import av
from pathlib import Path
from helper import DATA, begin, done, ok
from filament_tool import timelapse

begin()


def video(name: str, codec: str, pix: str, fmt: str) -> Path:
    p = Path(DATA) / name
    with av.open(str(p), "w", format=fmt) as f:
        s = f.add_stream(codec, rate=10)
        s.width, s.height, s.pix_fmt = 64, 48, pix
        for i in range(12):
            fr = av.VideoFrame(64, 48, "rgb24").reformat(format=pix)
            fr.pts = i
            f.mux(s.encode(fr))
        f.mux(s.encode(None))
    return p


def convert(p: Path) -> str:
    out = Path(DATA) / "out.mp4"
    out.unlink(missing_ok=True)
    try:
        timelapse.convert(p, out)
    except timelapse.LapseError as e:
        return str(e)
    except Exception as e:
        return type(e).__name__
    with av.open(str(out)) as f:
        return f"{f.streams.video[0].codec_context.name} {sum(1 for _ in f.decode(video=0))}"


a1 = video("a1.avi", "mjpeg", "yuvj420p", "avi")
ok("A1 and P1: turned into H.264", not timelapse.plays(a1) and convert(a1) == "h264 12", convert(a1))
out = Path(DATA) / "out.mp4"
ok("X1 and H2: played as it is", timelapse.plays(out))
timelapse.still(out, Path(DATA) / "p.jpg")
timelapse.still(a1, Path(DATA) / "q.jpg")
ok("their preview", all((Path(DATA) / n).read_bytes()[:2] == b"\xff\xd8" for n in ("p.jpg", "q.jpg")))
for codec, pix, fmt in (("magicyuv", "gbrp", "avi"), ("ffv1", "yuv420p", "avi"), ("mpeg4", "yuv420p", "mp4"), ("mjpeg", "yuvj420p", "matroska")):
    p = video(f"other-{codec}.{fmt}", codec, pix, fmt)
    said = convert(p)
    ok(f"{codec} in {fmt}: not unpacked", "h264" not in said and not timelapse.plays(p), said)
    timelapse.still(p, Path(DATA) / "r.jpg")
    ok(f"{codec} in {fmt}: no preview", not (Path(DATA) / "r.jpg").exists())
    (Path(DATA) / "r.jpg").unlink(missing_ok=True)
done()
