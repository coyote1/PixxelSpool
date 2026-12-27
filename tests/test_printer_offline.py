"""Switched off or refused: what a printer that cannot be reached is told apart by, and when it was seen last."""
import errno, json, threading, time
from helper import done
from filament_tool import bambu

bambu.CONFIG.write_text(json.dumps({"printers": [{"id": "z1", "name": "X", "serial": "31B000000000000", "ip": "192.0.2.1",
                                                  "code": "0"}, {"id": "z2", "name": "Y", "serial": "0390", "ip": "192.0.2.2",
                                                                 "code": "0"}]}))
bambu._SEEN.unlink(missing_ok=True)

# the serial number wins
two = {"print": {"device": {"extruder": {"info": [{"id": 0}, {"id": 1}]}}}}
assert bambu.printer_view(two, "H2C")["model"] == "H2C"
assert bambu.printer_view(two, "X2D")["model"] == "X2D"
assert bambu.printer_view(two, "")["model"] == "H2D"


class C:
    def __init__(s, e, on=None):
        s.e = e
        s.on = on
    def connect(s, *a, **k):
        if s.e:
            raise s.e
    def loop_start(s):
        s.on and s.on()
    def loop_stop(s):
        pass
    def disconnect(s):
        pass
    def publish(s, *a):
        pass
    def subscribe(s, *a):
        pass


def once(pid, e, answer=False):
    t = bambu.BambuThread(pid, lambda *a: None)
    t._reload.wait = lambda *_: (setattr(t, "_stop", True), True)[1]
    def mk(*a):
        con, dis = a[-2:]
        c = C(e)
        if answer:
            def on():
                con(c, None, None, 0)
                threading.Timer(1.2, dis).start()
            c.on = on
        return c
    bambu._client = mk
    t.run()
    return t.state


s = once("z1", OSError(errno.EHOSTUNREACH, "No route to host"))
assert s["offline"] and s["seen"] is None and "No route" in s["detail"], s
s = once("z1", ConnectionRefusedError(errno.ECONNREFUSED, "Connection refused"))
assert not s["offline"], s
s = once("z1", None, True)
assert s["offline"] and abs(s["seen"] - time.time()) < 5 and "lost" in s["detail"], s
s = once("z1", TimeoutError("timed out"))
assert s["offline"] and s["seen"], s
s = once("z2", OSError(errno.EHOSTUNREACH, "No route to host"))
assert s["seen"] is None

done()
