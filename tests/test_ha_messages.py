"""Messages through Home Assistant: the name that lets a later message replace an earlier one, and the picture of the print."""
import re
from helper import begin, done, ok
from filament_tool import hapush, push

begin()
for k in ("test", "pause:12345:18", "pause:local::A rather long file name for the test.gcode.3mf@2026-12-21T03:40:44:18",
          "finish:local::Würfel.3mf@x", "x" * 52, "x" * 53, "a\nb"):
    t = hapush.message("T", "B", "/", k, True)["data"]["tag"]
    ok("short and plain enough for Apple", len(t.encode()) <= 64 and re.fullmatch(r"[\x21-\x7e]+", t), (k, t))
long = "pause:local::" + "n" * 60 + "@1:18"
ok("a shortened name stays the same", hapush._tag(long) == hapush._tag(long))
ok("another message has another one", hapush._tag(long) != hapush._tag(long[:-1] + "9"))
sent = []
push.picture = lambda pid: b"\xff\xd8x"
hapush._config = lambda: {}
hapush._call = lambda cfg, m, p, body=None, t=10, raw=None, ctype="", timeout=0: sent.append((p, raw)) or {}
urls = [hapush._picture("p2") for _ in range(11)]
ok("addresses", all(re.fullmatch(r"/media/local/pixxelspool/p2-\d\.jpg", u) for u in urls), urls)
ok("ten pictures in turn: a phone never shows the one before", len(set(urls[:10])) == 10 and urls[10] == urls[0], urls)
ok("sent under this name", all(u.rsplit("/", 1)[1].encode() in s[1] for u, s in zip(urls, sent)))
ok("strange printer id", re.fullmatch(r"/media/local/pixxelspool/printer-\d\.jpg", hapush._picture("Ä?/..")))
push.picture = lambda pid: None
ok("no picture", hapush._picture("p2") == "")

done()
