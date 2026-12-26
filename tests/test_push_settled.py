"""Home Assistant restarts while a message goes out: tried again later, but not once it is settled (the spool is back) or a
newer message has taken its place."""
import threading
import time

from helper import begin, done, ok
from filament_tool import db, hapush, homeassistant, push

begin()
homeassistant.load_config = lambda: {"url": "http://ha.test", "token": "x"}
with push.ha_edit() as ha:
    ha.update(phones=["mobile_app_a"], names={"mobile_app_a": "A"})
got, up = [], False
waits = []              # the pauses before a retry: each one ends when the test says so


def call(cfg, method, path, body=None, *a, **k):
    if not up:
        raise ValueError("Home Assistant not reachable (test)")
    got.append(body["message"])


class Time:
    time = staticmethod(time.time)

    @staticmethod
    def sleep(s):
        if s:
            e = threading.Event()
            waits.append(e)
            e.wait(5)


hapush._call, hapush.time = call, Time()


def until(n):
    for _ in range(500):
        if len(waits) >= n:
            return
        threading.Event().wait(0.01)


def settle(n):
    """Pause n is over, wait for what comes of it."""
    waits[n].set()
    for t in [t for t in threading.enumerate() if t.name == "ha-push"]:
        t.join(1)


db.init()
with db.session(write=True) as conn:
    pid = conn.execute("SELECT id FROM products LIMIT 1").fetchone()[0]
    conn.execute("INSERT INTO spools (id, product_id, needs_return) VALUES (1, ?, 1), (2, ?, 1), (3, ?, 1)", (pid,) * 3)
hapush.send_later("Put it back", "Slot A1", "/", "removed:1", "normal")
until(1)
hapush.clear({"removed:1"})
[t.join(1) for t in threading.enumerate() if t.name == "ha-clear"]
up = True
settle(0)
ok("the spool is back, said on another phone: not told any more", got == [], got)

up = False
for n, key in (2, "ret:2:2026-01-01 10:00:00"), (3, "removed:3"):      # the reminder, and when it was taken out
    hapush.send_later("Put it back", f"Slot A{n}", "/", key, "normal")
    until(n)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET needs_return = 0 WHERE id = 2")         # scanned, or put back on a page
up = True
settle(1)
settle(2)
ok("put back in PixxelSpool: only the other one", got == ["Slot A3"], got)
got.clear()

up = False
hapush.send_later("Print", "old", "/", "print:1", "normal")
until(4)
up = True
hapush.send_later("Print", "new", "/", "print:1", "normal")
[t.join(0.3) for t in threading.enumerate() if t.name == "ha-push"]
settle(3)
ok("the newer one stays", got == ["new"], got)

got.clear()
up = False
hapush.send_later("Print", "waits", "/", "print:2", "normal")
hapush.send_later("Without a name", "x", "/", "", "normal")
until(6)
up = True
settle(4)
settle(5)
ok("the others still come", sorted(got) == ["waits", "x"], got)

done()
