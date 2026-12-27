"""A printer that speaks MQTT over TLS on 127.0.0.1 like a real one, and a BambuThread connected to it. It can answer late, twice, not at all or
with a refusal, lose the connection in the middle of a command, start anew and send half reports."""
import copy, datetime, json, socket, ssl, threading, time

from helper import DATA
from filament_tool import bambu


def _tls() -> ssl.SSLContext:
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization as s
    from cryptography.hazmat.primitives.asymmetric import ec
    k, now = ec.generate_private_key(ec.SECP256R1()), datetime.datetime.now(datetime.timezone.utc)
    name = x509.Name([x509.NameAttribute(x509.oid.NameOID.COMMON_NAME, "test")])
    c = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key()).serial_number(1)
         .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=9)).sign(k, hashes.SHA256()))
    f = f"{DATA}/fake-printer.pem"
    with open(f, "wb") as o:
        o.write(k.private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()) + c.public_bytes(s.Encoding.PEM))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(f)
    return ctx


class Fake:
    """report: its full state. how[command] = {"answer": "ok" / "fail" / None / "twice", "after": seconds until the answer, "reason",
    "does": what its report says then (a dict or a function of the command), "in": seconds until it does, "cut": the connection ends first}"""

    def __init__(self, serial: str, report: dict):
        self.serial, self.report, self.how, self.got, self.conns, self.deaf, self.stuck = serial, copy.deepcopy(report), {}, [], [], False, False
        self.lock, self.ctx, self.srv = threading.RLock(), _tls(), socket.create_server(("127.0.0.1", 0))
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            c, _ = self.srv.accept()
            if self.deaf:
                c.close()
            else:
                threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _client(self, c):
        try:
            c = self.ctx.wrap_socket(c, server_side=True)
            f = c.makefile("rb")
            while True:
                while self.stuck:       # connected, but takes nothing in
                    time.sleep(.05)
                head, n, shift = f.read(1)[0], 0, 0
                while True:
                    b = f.read(1)[0]
                    n |= (b & 127) << shift
                    shift += 7
                    if b < 128:
                        break
                body = f.read(n)
                if len(body) < n:       # cut off in the middle
                    break
                kind = head >> 4
                if kind == 1:
                    c.sendall(b"\x20\x02\x00\x00")
                elif kind == 8:
                    c.sendall(b"\x90\x03" + body[:2] + b"\x00")
                    self.conns.append(c)
                elif kind == 12:
                    c.sendall(b"\xd0\x00")
                elif kind == 3:
                    t = 2 + int.from_bytes(body[:2], "big")
                    self._request(json.loads(body[t:]))
        except (OSError, IndexError):
            pass
        finally:
            self.conns = [x for x in self.conns if x is not c]
            c.close()

    def send(self, data: dict):
        """To everybody connected, without a change of its own state."""
        topic = f"device/{self.serial}/report".encode()
        b = len(topic).to_bytes(2, "big") + topic + json.dumps(data).encode()
        n, head = len(b), b"\x30"
        while True:
            n, x = n >> 7, n & 127
            head += bytes([x | (128 if n else 0)])
            if not n:
                break
        with self.lock:
            for c in list(self.conns):
                try:
                    c.sendall(head + b)
                except OSError:
                    pass

    def say(self, **k):
        """It changes and reports only what changed."""
        with self.lock:
            bambu.merge(self.report, k)
            self.send({"print": {"command": "push_status", "msg": 1, **k}})

    def cut(self):
        for c in list(self.conns):
            try:
                c.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _request(self, msg: dict):
        part, body = next(iter(msg.items()))
        cmd = body.get("command")
        if cmd == "pushall":
            return self.send({"print": {"command": "push_status", "msg": 0, **self.report}}) if self.report else None
        if cmd == "get_version":
            return self.send({"info": {**body, "module": []}})
        self.got.append((part, copy.deepcopy(body)))
        how = {"answer": "ok", "after": 0, "in": .3, **self.how.get(cmd, {})}
        if how.get("cut"):
            return self.cut()

        def run():
            time.sleep(how["after"])
            if how["answer"]:       # a real one sends the command back with its result
                fail = how["answer"] == "fail"
                for _ in range(2 if how["answer"] == "twice" else 1):
                    self.send({part: {**body, "result": "fail" if fail else "success", "reason": how.get("reason", "")}})
                if fail:
                    return
            does = how.get("does")
            if does is not None:
                time.sleep(max(0, how["in"]))
                self.say(**(does(body) if callable(does) else does))
        threading.Thread(target=run, daemon=True).start()

    def names(self) -> list:
        return [b["command"] for _, b in self.got]


def until(what, wait: float = 8) -> bool:
    end = time.time() + wait
    while time.time() < end:
        if what():
            return True
        time.sleep(.03)
    return False


def connect(serial: str, report: dict, pid: str = "p1", on_change=None, alone: bool = True):
    """(the fake printer, the thread of PixxelSpool that is connected to it)"""
    from filament_tool import live
    from filament_tool.api import machines
    f = Fake(serial, report)
    cfg = {"id": pid, "name": pid, "ip": "127.0.0.1", "serial": serial, "code": "12345678", "on": True}
    if alone:
        live.printers.clear()
        _cfgs.clear()
        _ports.clear()
    _cfgs[pid], _ports[serial] = cfg, f.port
    t = live.printers[pid] = bambu.BambuThread(pid, on_change or machines._bambu_changed)
    t._fetch_weights = lambda jb: setattr(t, "_fetching", False)
    t.start()
    assert until(lambda: t.fresh and t.state["status"] == "connected"), "not connected"
    return f, t


_cfgs: dict = {}
_ports: dict = {}
bambu.get, bambu.printers = lambda pid: _cfgs.get(pid), lambda: list(_cfgs.values())
_made = bambu._client


def _to_fake(serial, *a):
    c = _made(serial, *a)
    was = c.connect
    c.connect = lambda ip, port, **k: was(ip, _ports[serial], **k)
    return c


bambu._client = _to_fake
