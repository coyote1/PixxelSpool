"""The backup on a network share: complete or not there, the older ones stay when something goes wrong, and the reason is said in
words. A small FTP server in memory plays the share, SMB errors come from a stand-in."""
import io
import socket
import threading
import zipfile
from helper import begin, done, new_spool, ok
from filament_tool import offsite

BROKE = "The connection broke off during the upload"


class Ftp:
    """fault: "cut" (gone in the middle of the file), "quota" (the share is full), "norename", "nolist" (refuses an empty folder)"""
    def __init__(self):
        self.files, self.fault, self.srv = {}, "", socket.create_server(("127.0.0.1", 0))
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        while True:
            c, _ = self.srv.accept()
            threading.Thread(target=self.talk, args=(c,), daemon=True).start()

    def talk(self, c):
        say = lambda t: c.sendall((t + "\r\n").encode())
        say("220 hello")
        old = ""
        for line in c.makefile("rb"):
            cmd, _, a = line.decode().strip().partition(" ")
            if cmd == "PASS":
                say("230 in" if a == "right" else "530 Login incorrect.")
            elif cmd in ("EPSV", "PASV"):
                d = socket.create_server(("127.0.0.1", 0))
                n = d.getsockname()[1]
                say(f"229 ok (|||{n}|)" if cmd == "EPSV" else f"227 ok (127,0,0,1,{n >> 8},{n & 255})")
            elif cmd == "NLST" and self.fault == "nolist" and not self.files:
                say("550 No files found")
            elif cmd == "NLST":
                say("150 go")
                x = d.accept()[0]
                x.sendall("".join(n + "\r\n" for n in self.files).encode())
                x.close()
                say("226 done")
            elif cmd == "STOR":
                say("150 go")
                x = d.accept()[0]
                self.files[a] = b""
                while chunk := x.recv(4096):
                    self.files[a] += chunk
                    if self.fault == "cut":
                        x.close()
                        c.shutdown(socket.SHUT_RDWR)
                        return
                x.close()
                say("552 Exceeded storage allocation" if self.fault == "quota" else "226 done")
            elif cmd == "RNFR":
                old = a
                say("502 no" if self.fault == "norename" else "350 go")
            elif cmd == "RNTO":
                self.files[a] = self.files.pop(old)
                say("250 ok")
            elif cmd == "DELE":
                say("250 ok" if self.files.pop(a, None) is not None else "550 no")
            else:
                say({"USER": "331 password", "QUIT": "221 bye"}.get(cmd, "200 ok"))


begin()
new_spool()
share = Ftp()
CFG = {"type": "ftp", "host": "127.0.0.1", "port": share.port, "user": "u", "password": "right", "path": "", "keep": 2}
offsite.save(CFG)
OLD = {f"pixxelspool-2025-01-0{n}-0330.zip": b"old" for n in (1, 2)}


def go(fault: str = ""):
    share.fault = fault
    share.files = {} if fault == "nolist" else {**OLD, "holiday.zip": b"mine"}
    return offsite.run()


def new() -> list:
    return [n for n in share.files if n not in OLD and n != "holiday.zip"]


for fault in ("", "norename", "nolist"):
    r = go(fault)
    ok(f"{fault or 'all well'}: uploaded", r["ok"] and new() == [r["file"]] and zipfile.ZipFile(io.BytesIO(share.files[r["file"]])).testzip() is None, (r, list(share.files)))
    ok(f"{fault or 'all well'}: the oldest one went, nothing else", fault == "nolist" or r["removed"] == 1 and min(OLD) not in share.files and "holiday.zip" in share.files, list(share.files))
for fault, text in (("cut", BROKE), ("quota", "552 Exceeded storage allocation")):
    r = go(fault)
    ok(f"{fault}: said, and the older ones are all there", r.get("error") == text and OLD.items() <= share.files.items(), (r, list(share.files)))
    ok(f"{fault}: nothing that looks like a backup", not [n for n in new() if not n.endswith(offsite.PART)], new())
ok("the bell knows since when", offsite.failed().get("error") == "552 Exceeded storage allocation", offsite.failed())
# two PixxelSpool use the same folder
tag = offsite.load()["tag"]
share.fault, share.files = "", {f"pixxelspool-2025-01-0{n}-0330-{t}.zip": b"x" for n in (1, 2, 3) for t in ("beef", tag)}
half = "pixxelspool-2025-01-04-0330-beef.zip" + offsite.PART
share.files[half] = b"the other one is uploading right now"
offsite.save(CFG)
r = offsite.run()
ok("the backups of the other one stay", r["removed"] == 2 and len([n for n in share.files if "-beef." in n]) == 4 and half in share.files, list(share.files))
ok("its own are tidied up", sorted(n for n in share.files if f"-{tag}." in n) == [f"pixxelspool-2025-01-03-0330-{tag}.zip", r["file"]], list(share.files))
# the clock was ahead for a while: backups with a later date lie there
AHEAD = {f"pixxelspool-2031-01-0{n}-0330-{tag}.zip": b"x" for n in (1, 2, 3)}
share.files = dict(AHEAD)
r = offsite.run()
ok("the clock was ahead: the one just uploaded stays", r["ok"] and r["file"] in share.files, (r, list(share.files)))
offsite.save({**CFG, "password": "wrong"})
r = go()
ok("wrong password", r.get("error") == "Sign-in failed: 530 Login incorrect." and not new(), r)

# changed in the options while one is uploading
zipped = offsite.make_zip
for what, change in (("removed", offsite.delete), ("another folder", lambda: offsite.save({**CFG, "path": "other"}))):
    offsite.delete()
    offsite.save(CFG)
    offsite.make_zip = lambda: (change(), zipped())[1]
    r = go()
    c = offsite.load()
    ok(f"{what} meanwhile: its result is not kept as that of the new one", r["ok"] and not c.get("last") and offsite.CONFIG.exists() == bool(c.get("host")), c)
offsite.make_zip = zipped
offsite.save(CFG)

from smb.base import NotConnectedError, SMBTimeout  # noqa: E402


class Smb:
    def __init__(self, e):
        self.e = e

    def put(self, *a):
        raise self.e

    ensure_dir = close = lambda self: None
    list = lambda self: []
    remove = lambda self, name: None


for e in (NotConnectedError("Not connected to server"), SMBTimeout(), ConnectionResetError(54, "reset")):
    offsite._connect = lambda c: Smb(e)
    ok(f"SMB, {type(e).__name__}: said in words", offsite.run().get("error") == BROKE, offsite.load().get("last"))


def no_room(*a):
    raise OSError(28, "No space left on device")


offsite._connect, offsite._write = lambda c: Smb(EOFError()), no_room
ok("the result cannot be saved: no error of its own", offsite.run().get("error") == BROKE)

done()
