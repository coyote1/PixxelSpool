"""A page that is still open from before the update knows neither the new messages nor their texts: it showed the question about
counting in English with "Got it", and the question never came back. It gets nothing now, and once it is loaded anew everything comes.
And the film before what's new: once on every device, only from an update, and never in the way of what follows."""
import re

from helper import Client, ROOT, begin, done, ok

begin(first_version="1.4.0-beta.1", setup_done=True)
from filament_tool import __version__, news, settings
from filament_tool.main import app

c, OLD, STATIC = Client(app), "1.4.1-beta.3", ROOT / "filament_tool" / "static"
ask = lambda since, page=None, got="": c.get(f"/api/news?since={since}&got={got}" + ("" if page is None else f"&page={page}")).json()
seen = lambda **k: c.request("POST", "/api/news/seen", {"id": "count-installs", **k}).status_code == 200
rel = next(n["id"] for n in news.NEWS if n["id"].startswith("1.5.0"))


def reset(**k) -> None:
    with settings._lock:
        cur = settings.load()
        cur.update({"count_installs": None, "news_seen": [], "lan_control": True, **k})
        settings._store(cur)


reset()
r = ask(OLD)
ok("the old page: nothing to show", r["item"] is None and not r["notes"] and not r["more"], r)
ok("and what it remembers as seen stays", r["version"] == OLD, r["version"])      # it stores this version: with the new one, what's new would be lost
ok("one without a memory keeps none", ask("")["version"] == "", ask("")["version"])
ok("the page of another version as well", ask(OLD, "1.4.9")["item"] is None)
r = ask(OLD, __version__)
ok("loaded anew: what's new, with its film", (r["item"] or {}).get("id") == rel and r["item"].get("film") and r["version"] == __version__, r["item"] and r["item"]["id"])
r = ask(__version__, __version__)
ok("at the next start the question, with yes and no", (r["item"] or {}).get("id") == "count-installs" and r["item"]["yes"] and r["item"]["no"], r["item"])
ok("closed without an answer (as an old page does)", seen() and seen(answer=None) and seen(answer="yes") and settings.load()["count_installs"] is None)
ok("it comes again", (ask(__version__, __version__)["item"] or {}).get("id") == "count-installs", settings.load()["news_seen"])
ok("what the device remembers does not hold it back", (ask(__version__, __version__, "count-installs")["item"] or {}).get("id") == "count-installs")
for answer in (True, False):
    reset()
    ok(f"answered {answer}", seen(answer=answer) and settings.load()["count_installs"] is answer)
    ok("and never asked again", ask(__version__, __version__)["item"] is None and seen() and settings.load()["count_installs"] is answer)
ok("looked at by hand: always", c.get("/api/news?show=count-installs").json()["item"]["id"] == "count-installs")
reset(first_version=__version__)
ok("a new installation: no film, no question", ask("", __version__)["item"] is None, ask("", __version__)["item"])
settings.save({"setup_done": False})
ok("nor while it is set up", ask("", __version__)["item"] is None)

# the film
for n in (n for n in news.NEWS if n.get("film")):
    for shape in ("16x9", "9x16"):
        f = STATIC / "news" / f"{n['film']}-{shape}.mp4"
        data = f.read_bytes()
        ok(f"{f.name}: small, and it can start before it is loaded", len(data) < 8 * 1024 * 1024 and 0 < data.find(b"moov") < data.find(b"mdat"), len(data))
        ok(f"{f.name}: a title picture", f.with_suffix(".webp").read_bytes()[8:12] == b"WEBP")
        # Safari plays a film only from a server that sends parts of it
        r = c.request("GET", f"/static/news/{f.name}", headers={"range": "bytes=1000-1999", "accept-encoding": "gzip"})
        h = {k.lower(): v for k, v in dict(r.headers).items()}
        ok(f"{f.name}: a part of it", r.status_code == 206 and h.get("content-range") == f"bytes 1000-1999/{len(data)}" and h.get("content-type") == "video/mp4" and "content-encoding" not in h, (r.status_code, h))
js = (STATIC / "js" / "news.js").read_text(encoding="utf-8")
film = re.search(r"async function filmWindow\(.*?\n}\n", js, re.S).group(0)
ok("the page says its version", "&page=${encodeURIComponent(window.PS_RELEASE" in js)
ok("loaded only at a tap", film.index("go.onclick") < film.index('".mp4"') and "<video" not in film and "autoplay" not in film)
ok("played in the page, not in the phone's own player", "playsInline = true" in film)
ok("one that cannot be played does not hold up what follows", "film.onerror" in film and re.search(r"await filmWindow\(n\.film\); await newsWindow\(r, seen\)", js))
ok("silent as soon as it is left", film.index("await shown") < film.index("film.pause()"))
done()
