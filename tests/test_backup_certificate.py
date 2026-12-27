"""The network backup over FTPS: a valid certificate is checked and may change, any other is remembered with the first sign-in. When it
is not the expected one, neither the user name nor the password nor a file goes to the server until the user trusts it."""
import json
import socket
import ssl
import threading
import zipfile
from pathlib import Path
from helper import DATA, begin, done, new_spool, ok, refused
from tls_certs import Cert
from filament_tool import offsite
from filament_tool.api import backups

BROKE = "The connection broke off during the upload"


class Ftps:
    """cert: what it shows, data: another one for the files. fault: "hello" (gone while the encryption starts), "cut" (gone in the
    middle of the file), "gone" (at its end, without a word), "plain" (knows no encryption). said: every command of the last backup"""

    def __init__(self, family=socket.AF_INET, ip="127.0.0.1"):
        self.ip, self.family, self.files, self.said, self.fault, self.cert, self.data = ip, family, {}, [], "", None, None
        self.srv = socket.create_server((ip, 0), family=family)
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            c, _ = self.srv.accept()
            threading.Thread(target=self.talk, args=(c,), daemon=True).start()

    def talk(self, c):
        try:
            self._talk(c)
        except OSError:         # the other side hung up
            pass
        finally:
            c.close()

    def _talk(self, c):
        say = lambda t: c.sendall((t + "\r\n").encode())
        said = self.said        # of this connection: its last word may come after the next backup has begun
        say("220 hello")
        f, old, d = c.makefile("rb"), "", None
        while line := f.readline():
            cmd, _, a = line.decode().strip().partition(" ")
            said.append(cmd)
            if cmd == "AUTH" and self.fault == "plain":
                say("500 not understood")
            elif cmd == "AUTH":
                say("234 go")
                if self.fault == "hello":
                    c.recv(20)
                    return
                c = self.cert.ctx.wrap_socket(c, server_side=True)
                f = c.makefile("rb")
            elif cmd == "PASS":
                say("230 in" if a == "right" else "530 Login incorrect.")
            elif cmd in ("EPSV", "PASV"):
                d = socket.create_server((self.ip, 0), family=self.family)
                n = d.getsockname()[1]
                say(f"229 ok (|||{n}|)" if cmd == "EPSV" else f"227 ok (127,0,0,1,{n >> 8},{n & 255})")
            elif cmd in ("NLST", "STOR"):
                say("150 go")
                try:
                    x = (self.data or self.cert).ctx.wrap_socket(d.accept()[0], server_side=True)
                    if cmd == "NLST":
                        x.sendall("".join(n + "\r\n" for n in self.files).encode())
                    else:
                        got = b""
                        while chunk := x.recv(4096):
                            got = self.files[a] = got + chunk
                            if self.fault == "cut":
                                x.close()
                                return
                    if cmd == "STOR" and self.fault == "gone":
                        x.close()
                        return
                    x.unwrap()
                    x.close()
                    say("226 done")
                except OSError:
                    say("426 broke off")
            elif cmd == "RNFR":
                old = a
                say("350 go")
            elif cmd == "RNTO":
                self.files[a] = self.files.pop(old)
                say("250 ok")
            elif cmd == "DELE":
                say("250 ok" if self.files.pop(a, None) is not None else "550 no")
            else:
                say({"USER": "331 password", "QUIT": "221 bye"}.get(cmd, "200 ok"))


begin()
new_spool()
nas = Ftps()
CFG = {"type": "ftps", "host": "localhost", "port": nas.port, "user": "u", "password": "right", "path": "", "keep": 9}
kept = lambda: (offsite.load().get("cert") or {}).get("sha256")


def go(cert=None, fault="", data=None, force=False) -> dict:
    """One backup. The server shows this certificate from now on."""
    nas.cert, nas.fault, nas.data = cert or nas.cert, fault, data
    nas.said = []
    return offsite.run(force)


def fresh(**k):
    offsite.delete()
    offsite.save({**CFG, **k})


def silent(name: str, r: dict, text: str, seen: str):
    ok(f"{name}: said", r.get("error") == text, r)
    ok(f"{name}: no name, no password, no file", set(nas.said) == {"AUTH"}, nas.said)
    ok(f"{name}: the page may ask about this one", offsite.public()["new_cert"] == seen, offsite.public())


def trusted(name: str, cert):
    ok(f"{name}: trusted", backups.offsite_trust({"cert": cert.sha256})["new_cert"] == "" and kept() == cert.sha256, offsite.load())
    ok(f"{name}: goes on", go()["ok"], offsite.load())


# signed by itself, as on most NAS
a, b = Cert(), Cert()
offsite.save(CFG)       # as after the update: nothing known of the server
r = go(a)
ok("first time: uploaded and remembered", r["ok"] and r["file"] in nas.files and kept() == a.sha256, (r, offsite.load()))
r = go()
ok("the same again: with one connection", r["ok"] and nas.said.count("AUTH") == 1, (r, nas.said))
offsite.save({**CFG, "password": "", "keep": 5, "cert": {"at": f"localhost:{nas.port}", "sha256": b.sha256}, "new_cert": b.sha256})
ok("changed settings keep it, the page cannot set it", kept() == a.sha256, offsite.load())
have = dict(nas.files)
silent("changed", go(b), offsite.CHANGED, b.sha256)
ok("changed: the backups there stay, the bell knows", nas.files == have and offsite.failed().get("error") == offsite.CHANGED, offsite.failed())
silent("changed, once more", go(force=True), offsite.CHANGED, b.sha256)
for wrong in ("", a.sha256, "0" * 64, None):
    ok("trusted is only the one the page asked about", refused(backups.offsite_trust, {"cert": wrong}) and kept() == a.sha256, wrong)
ok("the password is not in the answer", "right" not in json.dumps(offsite.public()))
trusted("changed", b)
ok("all well again", not offsite.failed() and refused(backups.offsite_trust, {"cert": b.sha256}), offsite.load())
silent("the old one again", go(a), offsite.CHANGED, a.sha256)
fresh()
ok("set up anew: remembered anew", go(a)["ok"] and kept() == a.sha256)
other = Ftps()
other.cert = b
offsite.save({**CFG, "port": other.port})
ok("another port is another server", offsite.run()["ok"] and kept() == b.sha256, offsite.load())
offsite.save({**CFG, "host": "127.0.0.1"})
ok("another address as well", go(a)["ok"] and offsite.load()["cert"] == {"at": f"127.0.0.1:{nas.port}", "sha256": a.sha256}, offsite.load())

# somebody else's backup file
fresh()
go(a)
_, blob = offsite.make_zip()
ok("no backup says which server is trusted", a.sha256.encode() not in blob)
path = Path(DATA) / "foreign.zip"
path.write_bytes(blob)
with zipfile.ZipFile(path, "a") as z:
    z.writestr("offsite.json", json.dumps({**offsite.load(), "cert": {"at": f"localhost:{nas.port}", "sha256": b.sha256}}))
ok("restoring one with another certificate in it changes nothing", backups._restore_upload(path, "")["ok"] and kept() == a.sha256, offsite.load())

# a valid one
v1, v2 = Cert(public=True), Cert(public=True)
fresh()
ok("valid: nothing to remember", go(v1)["ok"] and kept() == "", offsite.load())
ok("valid: may change", go(v2)["ok"] and kept() == "", offsite.load())
for name, cert in (("expired", Cert(public=True, days=(-90, -1))), ("wrong name", Cert("example.com", public=True)), ("signed by itself", a)):
    fresh()
    go(v1)
    silent(f"valid, then {name}", go(cert), offsite.EXPIRED, cert.sha256)
    trusted(f"valid, then {name}", cert)
ok("signed by itself, then valid: checked from now on", go(v1)["ok"] and kept() == "", offsite.load())
silent("and not back again", go(a), offsite.EXPIRED, a.sha256)
for name, cert in (("expired", Cert(days=(-90, -1))), ("wrong name", Cert("example.com", public=True)), ("TLS 1.2", Cert(tls=ssl.TLSVersion.TLSv1_2))):
    fresh()
    ok(f"{name} from the start: remembered", go(cert)["ok"] and kept() == cert.sha256 and go()["ok"], offsite.load())

# the files go over connections of their own
for name, cert in (("remembered", a), ("valid", v1)):
    fresh()
    go(cert)
    have = dict(nas.files)
    r = go(data=b)
    ok(f"{name}: another certificate for the files", r.get("error") == offsite.OTHER and nas.files == have and not offsite.public()["new_cert"], (r, list(nas.files)))
fresh()
ok("and with the very first backup", go(a, data=b).get("error") == offsite.OTHER and nas.files == have, offsite.load())

# broken off, refused
fresh()
r = go(a, "hello")
ok("gone while the encryption starts: nothing remembered, nothing sent", not r["ok"] and kept() is None and set(nas.said) == {"AUTH"}, (r, nas.said))
r = go(fault="plain")
ok("no encryption: no password", not r["ok"] and set(nas.said) <= {"AUTH", "QUIT"}, (r, nas.said))
offsite.save({**CFG, "password": "wrong"})
ok("wrong password: not remembered", not go()["ok"] and kept() is None, offsite.load())
offsite.save(CFG)
go()
r = go(b, "hello")
ok("gone while the encryption starts: the known one stays, nothing to trust", not r["ok"] and kept() == a.sha256 and not offsite.public()["new_cert"], (r, offsite.load()))
have = dict(nas.files)
for fault in ("cut", "gone"):
    r = go(a, fault)
    ok(f"{fault}: said, nothing that looks like a backup", r.get("error") == BROKE and not [n for n in nas.files if n not in have and not n.endswith(offsite.PART)], (r, list(nas.files)))
ok("and the next one works", go()["ok"] and kept() == a.sha256)

# changed while a backup runs: what the user set stays
fresh()
zipped = offsite._connect
offsite._connect = lambda c: (zipped(c), offsite.save({**CFG, "host": "127.0.0.1"}))[0]
go(a)
offsite._connect = zipped
ok("another server meanwhile: gets no certificate of the old one", kept() is None and offsite.load()["host"] == "127.0.0.1", offsite.load())

try:
    six = Ftps(socket.AF_INET6, "::1")
except OSError:
    six = None
if six:
    six.cert = a
    fresh(host="::1", port=six.port)
    ok("IPv6: remembered", offsite.run()["ok"] and kept() == a.sha256 and offsite.run()["ok"], offsite.load())
    six.cert = b
    ok("IPv6: changed", offsite.run().get("error") == offsite.CHANGED, offsite.load())
    six.cert = Cert("::1", public=True)
    ok("IPv6: valid", offsite.run()["ok"] and kept() == "", offsite.load())
done()
