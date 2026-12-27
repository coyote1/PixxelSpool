"""A restore that takes a while is started once more, or on another device: one after the other. At the same
time one was refused for what the other had just put there, and would then have put back its own state of before over it."""
import threading
import time
from helper import Client, begin, done, new_spool, ok

begin()
from filament_tool import db, settings
from filament_tool.api import backups
from filament_tool.main import app

names = []
for pct in (31, 32):
    new_spool()
    settings.save({"low_remain_pct": pct})
    names.append(str(db.backup(f"test{pct}", series=False).relative_to(db.DATA_DIR)))
settings.save({"low_remain_pct": 33})
inside, most, answers = [0], [0], {}
check = backups._check_restored


def slow():
    inside[0] += 1
    most[0] = max(most[0], inside[0])
    time.sleep(.4)
    inside[0] -= 1
    check()


backups._check_restored = slow


def restore(k, wait):
    time.sleep(wait)
    answers[k] = Client(app).post("/api/backups/restore", json={"name": names[k]}).status_code


threads = [threading.Thread(target=restore, args=(k, k * .15)) for k in (0, 1)]
[t.start() for t in threads]
[t.join() for t in threads]
ok("both are answered with yes", answers == {0: 200, 1: 200}, answers)
ok("never two at the same time", most[0] == 1, most)
with db.session() as conn:      # whichever of the two came last
    n = conn.execute("SELECT COUNT(*) FROM spools").fetchone()[0]
pct = settings.load()["low_remain_pct"]
ok("spools and settings are of one state", (n, pct) in ((1, 31), (2, 32)), (n, pct))
done()
