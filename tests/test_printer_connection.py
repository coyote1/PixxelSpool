"""The connection to a printer against a small MQTT broker made here: errors and nonsense do not end it, another serial number starts anew."""
import json, socket, threading, time
from helper import done, ok
from plans import tray
from filament_tool import bambu
import paho.mqtt.client as mqtt

srv = socket.socket()

srv.bind(("127.0.0.1", 0))

srv.listen(9)

PORT = srv.getsockname()[1]

conns = []


def pub(topic, data):
    b = len(topic).to_bytes(2, "big") + topic.encode() + (data if isinstance(data, bytes) else json.dumps(data).encode())
    n = len(b)
    l = b""
    while True:
        x = n % 128
        n //= 128
        l += bytes([x | (128 if n else 0)])
        if not n:
            break
    conns[-1].sendall(b"\x30" + l + b)


def serve():
    while True:
        c, _ = srv.accept()
        conns.append(c)
        def rd(c=c):
            try:
                while d := c.recv(65536):
                    if d[0] == 0x10:
                        c.sendall(b"\x20\x02\x00\x00")
                    elif d[0] == 0x82:
                        c.sendall(b"\x90\x03" + d[2:4] + b"\x00")
                    elif d[0] == 0xC0:
                        c.sendall(b"\xd0\x00")
            except OSError:
                pass
        threading.Thread(target=rd, daemon=True).start()


threading.Thread(target=serve, daemon=True).start()
now = [None]


def fake(*a):  # a client without TLS, to the broker above
    k = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    k.on_message, k.on_connect, k.on_disconnect = a[-3:]
    o = k.connect
    k.connect = lambda host, port=0, *a, **kw: o("127.0.0.1", PORT, *a, **kw)
    now[0] = k
    return k


bambu._client = fake
threading.excepthook = lambda a: None
cfg = {"id": "p9", "ip": "127.0.0.1", "serial": "S1", "code": "x", "on": True}
bambu.get = lambda pid: dict(cfg)
boom = [False]


def chg(*a):
    if boom[0]:
        raise RuntimeError("database is locked")


def until(f, s=6):
    e = time.time() + s
    while time.time() < e:
        if f():
            return True
        time.sleep(.05)
    return False


th = bambu.BambuThread("p9", chg)
th.start()
st = lambda: (th.raw.get("print") or {}).get("gcode_state")
rep = lambda d: pub(f"device/{cfg['serial']}/report", d)


def alive():
    ok("connected", until(lambda: th.state["status"] == "connected" and th._mqtt))
    rep({"print": {"gcode_state": "IDLE"}})
    ok("fresh", until(lambda: th.fresh))
    boom[0] = True
    rep({"print": {"gcode_state": "PREPARE"}})
    until(lambda: st() == "PREPARE")
    time.sleep(.3)
    boom[0] = False
    rep({"print": {"gcode_state": "RUNNING", "task_id": "5"}})
    ok("an error in the booking: goes on receiving", until(lambda: st() == "RUNNING", 3), st())
    ok("and is known", until(lambda: (th.state.get("job") or {}).get("state") == "running", 3))
    for x in ([], "x", 5, b"{broken", {"print": None}, {"print": "x"}):
        rep(x)
    rep({"print": {"gcode_state": "PAUSE"}})
    ok("nonsense: goes on receiving", until(lambda: st() == "PAUSE", 3), st())
    rep({"print": {"gcode_state": "IDLE", "ams": "x"}})
    time.sleep(.5)
    ok("a report it cannot read: not taken as known", not th.fresh and now[0]._thread and now[0]._thread.is_alive())
    rep({"print": {"gcode_state": "IDLE", "ams": {"ams": [], "ams_exist_bits": "0"}}})
    ok("the next one counts again", until(lambda: th.fresh, 3))


def other():
    until(lambda: th.state["status"] == "connected" and th._mqtt)
    rep({"print": {"gcode_state": "FINISH", "subtask_id": "7", "ams": {"ams": [{"id": "0", "tray": [tray("0"), tray("1")]},
            {"id": "128", "tray": [tray("0", "ABS")]}], "ams_exist_bits": "11"},
                   "device": {"extruder": {"info": [{"id": 0}, {"id": 1}]}}}})
    ok("old printer", until(lambda: len(th.raw.get("print", {}).get("ams", {}).get("ams", [])) == 2))
    n = len(conns)
    cfg["serial"] = "S2"
    th.reload()
    ok("connects anew", until(lambda: len(conns) > n and th.state["status"] == "connected" and th._mqtt and th._serial == "S2", 8))
    time.sleep(.3)
    rep({"print": {"gcode_state": "IDLE", "ams": {"ams": [{"id": "0", "tray": [tray("0")]}], "ams_exist_bits": "1"}}})
    until(lambda: th.fresh)
    ok("another serial number: nothing of the old printer", [x["entity"] for x in bambu.ha_trays(th.raw)
                                                             if x["name"].startswith("AMS")] == ["bambu:0"]
       and "device" not in th.raw["print"], [x["name"] for x in bambu.ha_trays(th.raw)])


def hangs():
    class I:
        def wait_for_publish(s, t):
            pass
        def is_published(s):
            return False
    c, o = th._mqtt, th._mqtt.publish
    c.publish = lambda *a, **k: I()
    try:
        th.command({"print": {"command": "pause"}})
        ok("not sent: says so", False)
    except ValueError:
        ok("not sent: says so, connection ended", th._reload.is_set() or th._mqtt is not c)
    c.publish = o


def gone():
    full = lambda ids, bits: {"print": {"gcode_state": "IDLE", "ams": {"ams": [{"id": i, "tray": [tray("0")]} for i in ids],
                                                                       "ams_exist_bits": bits}}}
    def run(*reps, have=("0", "128")):
        s = {}
        since = {}
        bambu.merge(s, full(have, "11"))
        for r in reps:
            bambu.merge(s, json.loads(json.dumps(r)))
            bambu.drop_gone(s, r, since)
            since = {k: v - 200 for k, v in since.items()}
        return [u["id"] for u in s["print"]["ams"]["ams"]]
    a = full(["0"], "1")
    ok("unplugged AMS HT goes", run(a, a) == ["0"])
    ok("not at the first report", run(a) == ["0", "128"])
    b = full(["0"], "11")
    ok("bit still on: stays", run(b, b) == ["0", "128"])
    c = json.loads(json.dumps(a))
    del c["print"]["ams"]["ams_exist_bits"]
    ok("no bits: stays", run(c, c) == ["0", "128"])
    d = json.loads(json.dumps(a))
    del d["print"]["gcode_state"]
    ok("partial report: stays", run(d, d) == ["0", "128"])
    e = full(["0", "128"], "1")
    ok("listed: stays", run(e, e) == ["0", "128"])
    ok("back in between: stays", run(a, full(["0", "128"], "11"), a) == ["0", "128"])
    f = {"print": {"gcode_state": "IDLE", "ams": {"ams_exist_bits": "1"}}}
    ok("no list: stays", run(f, f) == ["0", "128"])
    g = full(["128"], "10")
    ok("unplugged AMS goes", run(g, g) == ["128"])


for f in (other, alive, hangs, gone):
    f()

done()
