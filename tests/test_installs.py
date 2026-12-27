"""Counting installations: once per version and never twice, only after it was told and not after a no, and nothing is sent along."""
import http.server
import json
import os
import threading

from helper import begin, done, ok
from filament_tool.api import system
from filament_tool import host, installs, news, settings, updater

begin()
asked, answer = [], [200]


class GitHub(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked.append((self.path, dict(self.headers)))
        self.send_response(answer[0])
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"ok")

    def log_message(self, *a):
        pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), GitHub)
threading.Thread(target=srv.serve_forever, daemon=True).start()
updater.DL, updater.REPO = f"http://127.0.0.1:{srv.server_port}", "pixxelhoff/pixxelspool"
installs.__version__, host.KIND = "1.5.0-beta.1", "docker"


def count() -> bool:
    installs._next = 0.0
    return installs.count()


ok("nothing in the mock mode", not count() and not asked, asked)
os.environ.pop("FILAMENT_MOCK")

settings.save({"setup_done": False})
ok("nobody was told yet: not counted", settings.load()["count_installs"] is None and not count() and not asked, asked)
settings.save({"count_installs": False, "setup_done": True})
ok("somebody said no: not counted", not count() and not asked, asked)
settings.save({"count_installs": True, "setup_done": False})
ok("not before it is set up", not count() and not asked, asked)
settings.save({"setup_done": True, "update_check": False})
ok("no check for updates: not counted", not count() and not asked, asked)
settings.save({"update_check": True})

answer[0] = 404
ok("the file is not there yet: not counted", not count() and len(asked) == 1 and settings.load()["counted"] == "", asked)
ok("and not asked again at once", not installs.count() and len(asked) == 1, asked)
answer[0] = 200
ok("counted", count() and len(asked) == 2 and settings.load()["counted"] == "1.5.0-beta.1", asked)
backup = settings.PATH.read_bytes()
path, head = asked[-1]
ok("the file of its kind", path == "/pixxelhoff/pixxelspool/releases/download/v1.5.0-beta.1/installed-docker.txt", path)
ok("nothing is sent along", "?" not in path and not {k.lower() for k in head} - {"accept", "accept-encoding", "host", "user-agent", "connection"}
   and head["User-Agent"] == "PixxelSpool-Updater", head)
ok("once per version", not count() and len(asked) == 2, asked)
installs.__version__ = "1.5.0"
ok("again with the next version", count() and len(asked) == 3, asked)
installs.__version__ = "1.5.0-beta.1"
ok("back to the version before: not once more", not count() and len(asked) == 3, asked)
settings.restore(backup)
installs.__version__ = "1.5.0"
ok("a backup from before restored: not once more", not count() and len(asked) == 3, asked)
installs.__version__, note = "1.5.0-patch.1", settings.note_counted


def full(_):
    raise OSError(28, "No space left on device")


settings.note_counted = full
ok("disk full: counted, and the look around goes on", count() and len(asked) == 4, asked)
ok("and not once more every few hours", not installs.count() and installs._next == float("inf") and len(asked) == 4, asked)
settings.note_counted, asked[:] = note, asked[:3]
installs.__version__ = "1.5.1-local.7"
ok("a test build has no release", not count() and len(asked) == 3, asked)
installs.__version__, host.KIND = "1.5.1", "desktop"
ok("a copy of the source code is not counted", not count() and len(asked) == 3, asked)
host.KIND = "haapp"
settings.save({"update_check": False})
ok("the Home Assistant app has no check to switch off", count() and asked[-1][0].endswith("/v1.5.1/installed-home-assistant.txt"), asked[-1])

# the message comes after an update, not on a new installation (its assistant says it), and once
ver, base = updater._ver, {"version": "1.5.0-beta.1", "since": "1.5.0-beta.1", "first_version": "", "prev_version": "1.4.1-beta.3", "setup_done": True,
                           "today": __import__("datetime").date(2027, 2, 1), "seen": [], "device_seen": [], "host": "docker", "models": [], "facts": set()}
due = lambda **k: (news.pick({**base, **k}, ver) or {}).get("id")
ok("told after the update", due() == "count-installs", due())
ok("what's new comes first", due(since="1.4.1-beta.3") == "1.5.0-beta.1", due(since="1.4.1-beta.3"))
ok("not on a new installation", due(first_version="1.5.0-beta.1") is None, due(first_version="1.5.0-beta.1"))
ok("not once it was answered", due(facts={"counting"}) is None and "counting" in system._news_facts()["facts"], system._news_facts()["facts"])
ok("None in a backup is no answer, a no stays one", settings.simple({"count_installs": None}) == {} and settings.simple({"count_installs": False}) == {"count_installs": False})

# the answer to the message, also from a second device where it was still open
def said(*answers):
    with settings._lock:
        cur = settings.load()
        cur["count_installs"] = None
        settings._store(cur)
    for a in answers:
        system.news_seen({"id": "count-installs", "answer": a})
    return settings.load()["count_installs"]


now = settings.load()["count_installs"]
ok("yes", said(True) is True)
ok("no", said(False) is False)
ok("a yes on a second device does not undo the no", said(False, True) is False)
ok("a no on a second device counts", said(True, False) is False)
with settings._lock:
    settings._store({**settings.load(), "news_seen": []})
ok("no answer: it comes again", said("yes") is None and said(None) is None and "count-installs" not in settings.load()["news_seen"], settings.load()["news_seen"])
settings.save({"count_installs": now if now is not None else True})

# a backup is put back: a no is not lost, and a backup from before the question does not ask again
before = settings.load()["count_installs"]
for here, saved, then in ((False, True, False), (True, False, False), (False, None, False), (True, None, True), (True, True, True)):
    settings.save({"count_installs": here})
    old = {k: v for k, v in settings.load().items() if k != "count_installs"} | ({} if saved is None else {"count_installs": saved})
    settings.restore(json.dumps(old).encode())
    ok(f"backup: {here} here, {saved} in it", settings.load()["count_installs"] is then, settings.load()["count_installs"])
settings.save({"count_installs": before})

# an answer that takes its time holds up nothing: the look around goes on at once
slow, begun = threading.Event(), threading.Event()
installs.__version__, installs._next, get = "1.6.0", 0.0, updater._get
updater._get = lambda *a, **k: (begun.set(), slow.wait(10))
t = __import__("time").monotonic()
installs.look()
ok("a slow answer holds up nothing", begun.wait(5) and __import__("time").monotonic() - t < 4 and "1.6.0" not in settings.load()["counted"])
slow.set()
[x.join(10) for x in threading.enumerate() if x.name == "count"]
ok("and it is noted when it is there", "1.6.0" in settings.load()["counted"].split())
updater._get = get
done()
