"""The Windows and the Mac app: another service has the port. The app says so and ends; it opened a window with the page of the
other service (or an empty one) and stayed in the menu bar without a server. Another PixxelSpool there is shown as before."""
import http.server
import os
import sys
import threading

from helper import begin, done, ok
from filament_tool import portcheck, settings, winapp

begin()
PAGE = [b"<title>Something else</title>"]


class Other(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(PAGE[0])

    def log_message(self, *a):
        pass


class Ended(Exception):
    pass


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Other)
threading.Thread(target=srv.serve_forever, daemon=True).start()
port = srv.server_address[1]
said, shown = [], []


def end(code):
    raise Ended(code)


class NoServer:         # the test needs no second server
    should_exit = False

    def __init__(self, *_):
        pass

    def run(self):
        said.append("server started")


import uvicorn  # noqa: E402
uvicorn.Server = NoServer
winapp.single_instance = lambda wait=0: True
leave = os._exit
winapp.say, winapp.open_window, os._exit = said.append, shown.append, end
winapp._quiet_std = lambda: None
sys.modules["pystray"] = None      # no icon in the test
taken, real = portcheck.taken, winapp.port_message
portcheck.taken = lambda _host, p: taken("127.0.0.1", p)      # the test opens nothing to the outside
winapp.port_message = lambda p, wait: real(p, 0)


def start(*args):
    said.clear(), shown.clear()
    kept, sys.argv = sys.argv, ["PixxelSpool", "--port", str(port), *args]
    try:
        winapp.main()
    except Ended:
        return True
    finally:
        sys.argv = kept
    return False


settings.save({**settings.load(), "lang": "de"})
ok("another service: the app ends", start())
ok("and says which port, in PixxelSpool's language", len(said) == 1 and str(port) in said[0] and "anderer Dienst" in said[0], said)
ok("no window with the page of the other service", not shown, shown)
settings.save({**settings.load(), "lang": "en"})
start("--no-browser")
ok("also when it starts with Windows, in English", len(said) == 1 and said[0].startswith("Another service already uses port"), said)
PAGE[0] = b"<title>PixxelSpool</title>"
ok("another PixxelSpool: shown, no message", start() and shown == [f"http://localhost:{port}"] and not said, (said, shown))
srv.shutdown()
srv.server_close()
start("--no-browser")
ok("port free: the server starts, nothing is said", said == ["server started"], said)
os._exit = leave
done()
