"""The token of Home Assistant controls the whole home: an answer that points to another server does not get it."""
import http.server, threading
from helper import begin, done, ok
from filament_tool import hapush, homeassistant, jsonfile

begin()
got, to = [], {}


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        go = to.get(self.server.server_port) if not self.path.startswith("/new") else None
        if not go:
            got.append(self.headers.get("Authorization"))
        self.send_response(302 if go else 200)
        if go:
            self.send_header("Location", go + "/new" + self.path)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"[]")
    do_POST = do_GET

    def log_message(self, *a):
        pass


def serve() -> int:
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return s.server_port


home, other = serve(), serve()
cfg = {"url": f"http://127.0.0.1:{home}", "token": "SECRET"}
jsonfile.save(homeassistant.CONFIG, cfg)
CALLS = {"test": lambda: homeassistant.test_connection(cfg["url"], "SECRET"), "states": lambda: homeassistant.fetch_states(cfg), "region": homeassistant.region,
         "meter": lambda: homeassistant.read_energy("sensor.a"), "switch": lambda: homeassistant.switch("switch.a", True),
         "message": lambda: hapush._call(cfg, "POST", "/api/services/notify/x", {})}


def asked() -> dict:
    out = {}
    for name, call in CALLS.items():
        got.clear()
        call()
        out[name] = list(got)
    return out


ok("no redirect: with the token", all(v == ["Bearer SECRET"] for v in asked().values()), asked())
to[home] = f"http://127.0.0.1:{other}"
ok("the same server at another port (http to https): with the token", all(v == ["Bearer SECRET"] for v in asked().values()), asked())
to[home] = f"http://localhost:{other}"
ok("another server: without", all(v == [None] for v in asked().values()), asked())
done()
