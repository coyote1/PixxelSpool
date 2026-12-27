"""Buttons in messages only go out while Home Assistant tells about the taps on them (a small WebSocket server stands in for it)."""
import base64
import hashlib
import json
import socket
import threading
import time
from helper import begin, done, ok
from filament_tool import habuttons, hapush, push

begin()
srv = socket.create_server(("127.0.0.1", 0))
admin, lines, asked = [True], [], []


def frame(o) -> bytes:
    d = json.dumps(o).encode()
    return bytes([0x81]) + (bytes([len(d)]) if len(d) < 126 else bytes([126]) + len(d).to_bytes(2, "big")) + d


def serve(c):
    f = c.makefile("rb")
    key = b""
    while (line := f.readline()) not in (b"\r\n", b""):
        if line.lower().startswith(b"sec-websocket-key:"):
            key = line.split()[1]
    c.sendall(b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: "
              + base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest()) + b"\r\n\r\n" + frame({"type": "auth_required"}))
    lines.append(c)
    while len(head := f.read(2)) == 2:
        n = head[1] & 127
        n = int.from_bytes(f.read(2), "big") if n == 126 else n
        mask, data = f.read(4), f.read(n)
        m = json.loads(bytes(b ^ mask[i % 4] for i, b in enumerate(data)))
        if m["type"] == "auth":
            c.sendall(frame({"type": "auth_ok"}))
        else:
            asked.append(m["event_type"])
            c.sendall(frame({"id": m["id"], "type": "result", "success": admin[0]}))


def accept():
    while True:
        threading.Thread(target=serve, args=(srv.accept()[0],), daemon=True).start()


def until(check, seconds=5):
    end = time.time() + seconds
    while not check() and time.time() < end:
        time.sleep(0.02)
    return bool(check())


threading.Thread(target=accept, daemon=True).start()
habuttons._endpoint = lambda: {"addr": srv.getsockname(), "host": "x", "path": "/", "token": "t"}
sent, got = [], []
hapush._config = lambda: {"managed": False}
hapush._call = lambda cfg, m, path, body=None, *a, **k: sent.append(json.loads(json.dumps(body))) or {}
habuttons.on_tap = got.append
with push.ha_edit() as ha:
    ha["phones"] = ["mobile_app_a", "mobile_app_b"]
push.set_kinds(push.KINDS)
name = "PIXXELSPOOL_" + "A1" * 12
send = lambda: hapush.send("T", "B", "/", "removed:1", buttons=[(name, "All {0} put back", 3)])
send()
a = [m["data"].get("actions") for m in sent]
ok("the first message connects and has its button", len(a) == 2 and a[0] and a[0][0]["title"] == "All 3 put back", a)
ok("each phone has a name of its own", a[0][0]["action"] != a[1][0]["action"] and all(x[0]["action"].startswith(name + "_") for x in a), a)
ok("it says which phone", hapush.phone_of(a[1][0]["action"][-6:]) == "mobile_app_b" and hapush.phone_of("") == "")
ok("one subscription for the taps", asked.count(habuttons.TAPPED) == 1, asked)
lines[-1].sendall(frame({"id": 4, "type": "event", "event": {"event_type": habuttons.TAPPED, "data": {"action": a[0][0]["action"]}}}))
ok("a tap arrives", until(lambda: got) and got == [a[0][0]["action"]], got)

# Home Assistant restarts, then refuses: the token of somebody who is no administrator
admin[0] = False
lines[-1].shutdown(socket.SHUT_RDWR)
ok("connection gone", until(lambda: habuttons._state["taps"] is None))
sent.clear()
t = time.time()
send()
ok("not told about taps: the message goes without buttons, soon", len(sent) == 2 and not any("actions" in m["data"] for m in sent) and time.time() - t < 5, sent)
habuttons._endpoint = lambda: None
habuttons._renew()
until(lambda: habuttons._state["taps"] is None)
sent.clear()
habuttons_hears = habuttons.hears
habuttons.hears = lambda: habuttons_hears(0.5)
send()
ok("not connected: without buttons", len(sent) == 2 and "actions" not in sent[0]["data"], sent)

done()
