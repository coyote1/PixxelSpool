"""Import from Spoolman: an address where something else answers, broken answers. The servers are made here."""
import json
import socket
import threading
from helper import Client, begin, done, ok
from filament_tool import main

begin()
c = Client(main.app)


def serve(raw: bytes) -> str:
    """A server that gives the same bytes to everybody; its address."""
    s = socket.create_server(("127.0.0.1", 0))

    def run():
        while True:
            con, _ = s.accept()
            try:
                con.recv(65536)
                con.sendall(raw)
                con.shutdown(socket.SHUT_WR)
                con.settimeout(1)
                con.recv(100)
            except OSError:
                pass
            con.close()
    threading.Thread(target=run, daemon=True).start()
    return "http://127.0.0.1:%d" % s.getsockname()[1]


def http(body: bytes) -> bytes:
    return b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(body) + body


def fetch(raw: bytes):
    return c.post("/api/spoolman/fetch", json={"url": serve(raw)})


for name, raw in (("SSH instead of a web server", b"SSH-2.0-OpenSSH_9.6\r\n"), ("no number as its status", b"HTTP/1.1 abc OK\r\n\r\n[]"),
                  ("broken parts", b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\nzz\r\n[]\r\n0\r\n\r\n"),
                  ("nested without end", http(b"[" * 200000 + b"]" * 200000)), ("a web page", http(b"<html>"))):
    r = fetch(raw)
    ok(f"{name}: says what is wrong", r.status_code == 409 and r.json()["error"] == "This address does not answer like Spoolman", (r.status_code, r.text[:100]))
r = fetch(http(json.dumps([{"id": 1, "filament": {"name": "Red", "material": "PLA", "vendor": {"name": "Own"}}, "extra": {"x": "[" * 100000}}]).encode()))
ok("an extra field nobody can read does not stop the import", r.status_code == 200 and len(r.json()["rows"]) == 1, (r.status_code, r.text[:100]))
done()
