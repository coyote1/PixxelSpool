"""A button is taught while PixxelSpool waits before it tries Home Assistant again: it tries at once, the minute for it does not run out."""
import time
from helper import begin, done, ok
from filament_tool import habuttons

begin()
habuttons._endpoint = lambda: {"addr": ("127.0.0.1", 9), "host": "x", "path": "/", "token": "t"}
habuttons.wanted = lambda: True
tried = []


class Away:
    def __init__(self, ep, timeout=15):
        tried.append(time.time())
        raise OSError("not there")


def until(check, seconds=3) -> bool:
    end = time.time() + seconds
    while not check() and time.time() < end:
        time.sleep(0.02)
    return bool(check())


habuttons._WS = Away
habuttons.start()
ok("not there, it waits", until(lambda: tried and habuttons.public()["error"]) and len(tried) == 1, tried)
time.sleep(0.2)
habuttons.learn("p1")
ok("tried again at once", until(lambda: len(tried) == 2), tried)
waits = []
habuttons._again = type("E", (), {"wait": staticmethod(waits.append), "clear": staticmethod(lambda: None)})
habuttons._pause(120)
habuttons.stop_learning()
habuttons._pause(120)
ok("short pauses while it is taught", waits == [5, 120], waits)
habuttons._stop.set()
done()
