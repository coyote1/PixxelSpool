"""A security update that installs itself and does not get through (files changed in the folder, no room, the release not there yet):
the bell said it is being installed, so it also says that it is still open. Tried again the next day, told once."""
import os
import time

from helper import Clock, begin, done, ok, watcher
from filament_tool import db, host, updater

begin()
os.environ.pop("FILAMENT_MOCK")
host.KIND, host.SELF_UPDATE, host.can_restart = "pi", True, lambda: True
updater.check = lambda force=False: {"available": True, "latest": "9.0.1", "tag": "v9.0.1", "security": "9.0.1", "security_tag": "v9.0.1", "error": ""}
updater.again = lambda: False
updater.git_checkout = lambda: False
updater.WORK = db.DATA_DIR / "work"      # never the folder of the program itself
updater.ROOT = db.DATA_DIR / "root"
clock = updater.time = Clock()
tries = []


def download(tag):
    tries.append(tag)
    raise ValueError("The new version is still being prepared on GitHub. Please try again in a few minutes.")


updater._download_verified = download
w = watcher()


def day() -> list:
    w._last_daily = None
    for _ in range(3):
        w.check()
        time.sleep(.2)
    with db.session() as conn:
        return [r["key"] for r in conn.execute("SELECT key FROM notices WHERE kind = 'update' ORDER BY id")]


got = day()
ok("being installed, then: still open", got == ["autoupd:9.0.1", "secupdate:9.0.1"], got)
ok("one try, not one with every new notice", len(tries) == 1, tries)
clock.go(86400)
got = day()
ok("the next day tried again, not told again", len(tries) == 2 and len(got) == 2, (tries, got))
updater._job.clear()
updater._job.update(running=False, done=False, error="x", target="9.0.2")
w.check()
with db.session() as conn:
    ok("one started by hand says so where it was started", not conn.execute("SELECT 1 FROM notices WHERE key LIKE '%9.0.2'").fetchone())
done()
