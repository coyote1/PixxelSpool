"""The certificates of the printers are only written down: which one per port, and when it changed. No connection waits for it, ends
because of it or is made for it, and neither the serial number nor the access code is in the file or the log."""
import json
import logging
import socket
import threading
import time
from helper import done, ok
from fake_printer import connect, until
from tls_certs import Cert
from filament_tool import bambu, camera, db, jsonfile, printercerts, printerfiles

SERIAL = "31B00A123456789"
CFG = {"id": "p1", "ip": "127.0.0.1", "serial": SERIAL, "code": "12345678"}
lines = []
h = logging.Handler()
h.emit = lambda r: lines.append(r.getMessage())
logging.getLogger("bambu").addHandler(h)
logging.getLogger("bambu").setLevel(logging.INFO)
said = lambda: [x for x in lines if "certificate" in x]


def entry(port: int) -> dict:
    e = jsonfile.load(printercerts.PATH).get(f"{bambu._mark(SERIAL)}:{port}")
    return e if isinstance(e, dict) else {}


one, two = Cert(), Cert()

# MQTT
f, t = connect(SERIAL, {"gcode_state": "IDLE"})
ok("MQTT: written down with the first connection, nothing in the log", until(lambda: entry(8883).get("sha256")) and not entry(8883)["changes"] and not said(), (entry(8883), lines))
first = entry(8883)


def again(cert=None):
    """The connection is lost and comes back, perhaps with another certificate."""
    if cert:
        f.ctx = cert.ctx
    f.cut()
    until(lambda: not t.fresh)
    t._reload.set()
    ok("connected again", until(lambda: t.fresh and t.state["status"] == "connected"), t.state)
    time.sleep(.2)


again()
ok("MQTT: the same one, nothing new", entry(8883) == first and not said(), entry(8883))
again(one)
e = entry(8883)
ok("MQTT: a change with its date", e["sha256"] == one.sha256 and [(c["from"], c["to"], c["since"]) for c in e["changes"]] == [(first["sha256"], one.sha256, first["since"])], e)
ok("MQTT: one line in the log", len(said()) == 1 and "p1" in said()[0] and "8883" in said()[0], said())


# the files, encryption from the first byte on
class Server:
    def __init__(self, talk):
        self.ctx, self.talk, self.count, self.srv = one.ctx, talk, 0, socket.create_server(("127.0.0.1", 0))
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            c = self.srv.accept()[0]
            self.count += 1
            try:
                self.talk(self.ctx.wrap_socket(c, server_side=True))
            except OSError:
                pass


def ftp(c):
    c.sendall(b"220 hello\r\n")
    for line in c.makefile("rb"):
        c.sendall({b"USER": b"331 password\r\n", b"PASS": b"230 in\r\n" if b"12345678" in line else b"530 no\r\n"}.get(line[:4], b"200 ok\r\n"))


def pictures(c):
    c.recv(80)
    pic = b"\xff\xd8picture"
    c.sendall((len(pic).to_bytes(4, "little") + bytes(12) + pic) * 2)


files = Server(ftp)
real = printerfiles._ImplicitFTP.connect
printerfiles._ImplicitFTP.connect = lambda self, ip, port: real(self, ip, files.port)
printerfiles._ftp(CFG).close()
ok("files: written down", until(lambda: entry(990).get("sha256") == one.sha256), entry(990))
files.ctx = two.ctx
try:
    printerfiles._ftp({**CFG, "code": "other"})
except Exception:
    pass
time.sleep(.2)
ok("files: another device that refuses the access code does not count", entry(990)["sha256"] == one.sha256, entry(990))
printerfiles._ftp(CFG).close()
ok("files: changed", until(lambda: len(said()) == 2) and entry(990)["sha256"] == two.sha256, entry(990))
ok("files: no connection of its own", files.count == 3, files.count)

# the camera of the A1 and P1 series
film = Server(pictures)
camera.JPEG_PORT = film.port
cam = camera.Camera(lambda: CFG, lambda: "eco")
cam._seen = time.time()
try:
    cam._stream_jpeg(CFG, "eco")
except ConnectionError:         # the end of the pictures
    pass
ok("camera: pictures, and written down", cam.seq == 2 and until(lambda: entry(film.port).get("sha256") == one.sha256) and film.count == 1, (cam.seq, entry(film.port)))

# nothing about it stops a connection
text = printercerts.PATH.read_text() + "\n".join(lines)
ok("no serial number, no access code", SERIAL not in text and SERIAL[3:] not in text and CFG["code"] not in text, text)
ok("goes with a reset", printercerts.PATH.name in db.RESET_FILES)
save, slow = jsonfile.save, threading.Event()


def stuck(path, *a, **k):
    if path == printercerts.PATH:
        slow.wait(20)
        raise OSError(28, "No space left on device")
    return save(path, *a, **k)


jsonfile.save = stuck
files.ctx = one.ctx
start = time.time()
printerfiles._ftp(CFG).close()
printerfiles._ftp(CFG).close()
ok("a disk that hangs: the connection does not wait", time.time() - start < 3, time.time() - start)
slow.set()
time.sleep(.2)
jsonfile.save = save
ok("a full disk: no line about what was not written", len(said()) == 2, said())
for bad in ('{"x', "[1]", json.dumps({f"{bambu._mark(SERIAL)}:990": 5}), json.dumps({f"{bambu._mark(SERIAL)}:990": {"sha256": 7, "changes": "x"}})):
    printercerts.PATH.write_text(bad)
    printerfiles._ftp(CFG).close()
    ok("a damaged file is started anew", until(lambda: entry(990).get("sha256") == one.sha256), bad)
printercerts.note(CFG, 990, None)
printercerts.note({}, 990, socket.socket)
for n in range(30):
    printercerts._keep("p1", SERIAL, 990, f"{n:064d}")
ok("only the last changes are kept", len(entry(990)["changes"]) == printercerts.KEEP and entry(990)["changes"][-1]["to"] == f"{29:064d}", len(entry(990)["changes"]))
done()
