"""Timelapses of a printer whose files are cut off or damaged, and one deleted while it is being played (Windows does not
delete an open file)."""
import ftplib
import re
import time
from pathlib import Path
import av
from helper import DATA, Client, begin, done, ok, printer
from filament_tool import main, printerfiles, timelapse
from filament_tool.api import videos

begin()
p = Path(DATA) / "v.mp4"
with av.open(str(p), "w", format="mp4") as f:
    s = f.add_stream("libx264", rate=10)
    s.width, s.height, s.pix_fmt = 64, 48, "yuv420p"
    for i in range(12):
        fr = av.VideoFrame(64, 48, "rgb24")
        fr.planes[0].update(bytes((x * x * 7 + i * 31) % 251 for x in range(fr.planes[0].buffer_size)))     # always the same: half of the file is half of the pictures
        fr = fr.reformat(format="yuv420p")
        fr.pts = i
        f.mux(s.encode(fr))
    f.mux(s.encode(None))
mp4 = p.read_bytes()
card = {"/timelapse/good_2026-01-02_10-00-00.mp4": mp4, "/timelapse/cut_2026-01-01_10-00-00.mp4": mp4[:len(mp4) // 2]}


class Card:
    def retrlines(self, cmd, cb):
        for k, v in card.items():
            if k.rsplit("/", 1)[0] == cmd.split(" ", 1)[1]:
                cb(f"-rw-rw-rw-   1 root  root {len(v):>9} Jan 01 14:30 {k.rsplit('/', 1)[1]}")

    def retrbinary(self, cmd, cb, blocksize=0):
        if cmd[5:] not in card:
            raise ftplib.error_perm("550")
        cb(card[cmd[5:]])

    def delete(self, path):
        del card[path]

    def quit(self):
        pass
    close = quit


printerfiles._ftp = lambda cfg: Card()
videos._lapse_cfg = lambda pid: {"ip": "127.0.0.1", "code": "x"}
printer("p1")
c = Client(main.app)


def fetch(i: str) -> dict:
    s = c.request("POST", f"/api/timelapse/{i}").json()
    for _ in range(200):
        if s.get("state") not in ("load", "convert"):
            break
        time.sleep(.02)
        s = c.get(f"/api/timelapse/{i}").json()
    return s


got = {v["name"].split("_")[0]: v["id"] for v in c.get("/api/timelapse?fresh=1").json()["videos"]}
ok("both are listed", set(got) == {"good", "cut"}, got)
ok("a good one can be watched", fetch(got["good"])["state"] == "ready")
s = fetch(got["cut"])
ok("a cut off one: the video is at fault, not the connection", s.get("error") == "This video is damaged or not finished yet.", s)
real = Path.unlink


def held(self, missing_ok=False):
    if self.suffix == ".mp4":
        raise PermissionError(13, "in use")
    return real(self, missing_ok)


here = timelapse.DIR / f"{got['good']}.mp4"
Path.unlink = held
r = c.request("DELETE", f"/api/timelapse/{got['good']}")
names = [v["name"] for v in c.get("/api/timelapse?fresh=0").json()["videos"]]
Path.unlink = real
ok("deleted while it is played: done, not an error", r.status_code == 200, r.text[:200])
ok("gone on the printer and in the list", len(card) == 1 and not any("good" in n for n in names), (list(card), names))
c.get("/api/timelapse?fresh=0")
ok("the file goes when it is free again", not here.exists())
# a video deleted at the printer: the copy here is the last one, and "they stay on your printers" is not true for it
card.update({"/timelapse/a_2026-01-03_10-00-00.mp4": mp4, "/timelapse/b_2026-01-04_10-00-00.mp4": mp4})


def ask_again() -> dict:
    """The list as the printer has it now: {first letters of the name: video}"""
    with timelapse._lock:
        timelapse._lists["p1"]["at"] = 0
    return {v["name"].split("_")[0]: v for v in c.get("/api/timelapse?fresh=1").json()["videos"]}


got = {k: v["id"] for k, v in ask_again().items()}
fetch(got["a"]), fetch(got["b"])
del card["/timelapse/a_2026-01-03_10-00-00.mp4"]
ask_again()
use = c.get("/api/cache").json()["timelapse"]
ok("two are here, one of them is the last copy", use["count"] == 2 and use.get("last") == 1, use)
c.request("DELETE", "/api/cache/timelapse")
here = {v["name"].split("_")[0]: v["here"] for v in c.get("/api/timelapse?fresh=0").json()["videos"]}
ok("the fetched ones deleted here: the last copy stays", here.get("a") is True and here.get("b") is False, here)
c.request("DELETE", f"/api/timelapse/{got['a']}")
ok("on its own it can be deleted", c.get("/api/cache").json()["timelapse"]["count"] == 0)
# watched while the printer still records it: later it is longer
timelapse.FRESH = 60
card["/timelapse/new_2026-01-05_10-00-00.mp4"] = mp4[:-500]
was = ask_again()["new"]
card["/timelapse/new_2026-01-05_10-00-00.mp4"] = mp4
s = fetch(was["id"])
ok("still being recorded: says so", s.get("error") == "This video is still being recorded. Try again later.", s)
now = next(v for v in c.get("/api/timelapse?fresh=1").json()["videos"] if v["name"].startswith("new"))
ok("trying again later is possible at once: the list is asked for anew", now["size"] == len(mp4) and fetch(now["id"])["state"] == "ready", (was, now))
ok("a number that is none: no error of the server", c.get("/api/timelapse/" + "a" * 3000).status_code < 500)
css = (Path(timelapse.__file__).parent / "static" / "css" / "timelapse.css").read_text(encoding="utf-8")
ok("the message and the button on the black stage do not take the dark letters of the light theme", ".lapload.bad .lapmsg { color: #" in css
   and re.search(r"\.lapload button[^{]*\{ color: #[^}]*background: ", css))
done()
