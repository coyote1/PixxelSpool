"""Import from Spoolman: an address where something else answers, broken answers, prices out of range. The servers are made here."""
import json
import socket
import threading
from helper import Client, begin, done, ok
from filament_tool import db, main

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

# the price of the filament becomes the price of the own line
rows = [{"id": 10 + i, "filament": {"name": "Red", "material": "PLA", "price": p, "vendor": {"name": f"Maker {i}"}}} for i, p in enumerate((19.996, -7, 1e12))]
got = fetch(http(json.dumps(rows).encode())).json()
r = c.post("/api/spoolman/commit", json={"token": got["token"], "choices": {str(x["sid"]): "custom" for x in got["rows"]}})
with db.session() as conn:
    prices = [x[0] for x in conn.execute("SELECT price FROM lines WHERE brand LIKE 'Maker %' ORDER BY brand")]
ok("a price below zero or beyond all bounds is left out", prices == [20.0, None, None], (r.status_code, prices))
# what is left on a spool stays what Spoolman says, to the gram
rows = [{"id": 900 + i, "filament": {"name": "Left", "material": "PLA", "weight": 1000, "vendor": {"name": "Own"}}, "remaining_weight": g} for i, g in enumerate((554, 4, 998, 1000, 0))]
r = c.post("/api/spoolman/file", data=json.dumps(rows).encode()).json()
ok("the preview: grams and whole percent", [(x["remain_g"], x["remain_pct"]) for x in r["rows"]] == [(554, 55), (4, 0), (998, 99), (1000, 100), (0, 0)], r)
got = c.post("/api/spoolman/commit", json={"token": r["token"], "choices": {str(x["sid"]): "custom" for x in r["rows"]}, "where": "reserve"}).json()
ok("imported: as many grams", [round((x["weight_g"] or x["net_g"] or 1000) * x["remain_pct"] / 100, 1) for x in got["spools"]] == [554, 4, 998, 1000, 0], got)
done()
