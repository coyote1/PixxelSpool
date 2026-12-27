"""A command the printer carries out without an answer: PixxelSpool goes on as soon as the report shows the new state (H2 series)."""
import threading, time
from helper import begin, done, mock_printer, ok

begin()
t = mock_printer("p1", {"print": {"on": False}})
is_on = lambda p: p.get("on") is True


def later(sec, what):
    def run():
        time.sleep(sec)
        what()
    return lambda payload: threading.Thread(target=run, daemon=True).start() if "xcam" in payload else None


def ask(command, shown=None, wait=2.0):
    t.command, t0 = command, time.time()
    r = t.request({"xcam": {"command": "x"}}, wait, shown)
    return r["ok"], time.time() - t0


def turn():
    t.raw["print"]["on"] = True


good, sec = ask(later(.2, turn), is_on)
ok(good and .5 < sec < 1.6, f"the report shows it: no waiting to the end ({sec:.1f} s)")
t.raw["print"]["on"] = False
good, sec = ask(later(9, turn), is_on, 1.0)
ok(good and sec >= 1, "nothing to see: it waits as before")


def refuse(payload):
    turn()
    t._replies[payload["xcam"]["sequence_id"]] = ("FAIL", "mqtt message verify failed", None)


good, sec = ask(refuse, is_on)
ok(not good, "a refusal counts, also when the report shows the state already")
done()
