"""After a power cut the router needs longer than the Pi: the daily look for a new version, a security update too, does not wait for
the next day but tries again after half an hour. And an answer that came is not asked for again."""
import json

from helper import Clock, begin, done, ok, watcher
from filament_tool import updater

begin()
clock = updater.time = Clock()
updater.__version__ = "1.0.0"
asked, up, log = [], [False], "## [1.0.1]\n### Security\n- x\n"


def get(url, *a, **k):
    asked.append(url)
    if not up[0] or up[0] == "half" and "CHANGELOG" in url:
        raise ValueError("No internet connection")
    return json.dumps([{"name": "v1.0.0"}, {"name": "v1.0.1"}]).encode() if "/tags" in url else log.encode()


updater._get = get
w, told = watcher(), []
w._update = lambda: told.append(updater.check()) or False
w.check()
ok("no answer at the start", len(told) == 1 and told[0]["error"], told)
up[0] = "half"
for _ in range(3):
    clock.go(60)
    w.check()
ok("not every half minute", len(told) == 1, len(told))
clock.go(updater.AGAIN)
w.check()
ok("half an hour later: the new version", len(told) == 2 and told[1]["latest"] == "1.0.1" and not told[1].get("security"), told[1:])
up[0] = True
clock.go(updater.AGAIN)
w.check()
ok("what is new in it was missing: asked again, a security update", len(told) == 3 and told[2].get("security") == "1.0.1", told[2:])
n = len(asked)
for _ in range(5):
    clock.go(updater.AGAIN)
    w.check()
ok("then it is enough for the day", len(told) == 3 and len(asked) == n, (len(told), len(asked) - n))
done()
