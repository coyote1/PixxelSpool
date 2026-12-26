"""An update that something gets in the way of: two devices at once, an answer of GitHub that breaks off, a disk that fills up.
The program files are whole afterwards. (The update itself: tools/dev/update_test.py)"""
import errno
import shutil
import socket
import sqlite3
import tempfile
import threading
import time
from pathlib import Path
from helper import done, ok
from filament_tool import guard, host, updater

root = Path(tempfile.mkdtemp())


def tree(d: Path, ver: str) -> None:
    (d / "filament_tool").mkdir(parents=True)
    for name in ("filament_tool/main.py", "filament_tool/a.py", "filament_tool/b.py", "VERSION", "run.py"):
        (d / name).write_text(ver)


def whole(ver: str) -> bool:
    return {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() and p.relative_to(root).parts[0] not in ("versionen", ".update")} == {
        "filament_tool/main.py", "filament_tool/a.py", "filament_tool/b.py", "VERSION", "run.py"} and all(
        (root / n).read_text() == ver for n in ("filament_tool/main.py", "filament_tool/b.py", "VERSION", "run.py"))


def files() -> list:
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def fails(call, *a) -> bool:
    try:
        call(*a)
        return False
    except Exception:
        return True


# ------------------------------------------------------------ the disk fills up while files are copied
left = [0]
real_copy, real_tree = shutil.copy2, shutil.copytree


def copy2(a, b, **k):
    if not left[0]:
        Path(b).write_bytes(b"")
        raise OSError(errno.ENOSPC, "No space left on device")
    left[0] -= 1
    return real_copy(a, b, **k)


def copytree(a, b, ignore=None):
    Path(b).mkdir()
    for p in sorted(Path(a).iterdir()):
        copy2(p, Path(b) / p.name)


guard.ROOT = updater.ROOT = root
updater.WORK, updater.VERSIONS = root / ".update", root / "versionen"
tree(root, "2.0.0")
tree(root / "versionen" / "v1.0.0", "1.0.0")
shutil.copy2, shutil.copytree = copy2, copytree
for n in range(5):
    left[0] = n
    ok(f"way back of the guard, full after {n} files: the program stays whole", fails(guard._restore, {"from": "1.0.0", "to": "2.0.0"}) and whole("2.0.0"), files())
left[0] = 99
guard._restore({"from": "1.0.0", "to": "2.0.0"})
ok("with room: the old version is back", whole("1.0.0"), files())
new = root / ".update" / "new"
shutil.rmtree(root / ".update")
tree(new, "3.0.0")
(new / "LICENSE").write_text("x")       # a file the old version does not have
for n in range(6):
    left[0] = n
    ok(f"swapping the files, full after {n}: the old version stays whole", fails(updater._swap, new) and whole("1.0.0"), files())
left[0] = 2
updater.__version__ = "1.0.0"
shutil.rmtree(root / "versionen")
ok("no half copy of the running version", fails(updater._save_current) and not list((root / "versionen").iterdir()), files())
shutil.copy2 = real_copy

# ------------------------------------------------------------ going back to a version before 1.2: its database could not be prepared
real_older = updater.db.for_older_version


def full(version):
    raise sqlite3.OperationalError("database or disk is full")


shutil.copytree = real_tree
shutil.rmtree(root)
tree(root, "2.0.0")
tree(root / "versionen" / "v1.0.0", "1.0.0")
updater.__version__, updater.db.for_older_version = "2.0.0", full
updater.git_checkout, updater._backup_db, updater._going_back = lambda: False, lambda *a: None, lambda *a: None
updater._run("v1.0.0", "v1.0.0", None)
ok("it is said that nothing changed, and nothing did", updater._job.get("error") and whole("2.0.0"), (updater._job, files()))
updater.db.for_older_version = lambda version: None
updater._run("v1.0.0", "v1.0.0", None)
ok("with room it goes through", updater._job.get("done") and whole("1.0.0"), (updater._job, files()))
updater.db.for_older_version = real_older
updater._job.clear()

# ------------------------------------------------------------ two devices press "Update" at the same moment
runs, said = [], []
host.KIND, host.SELF_UPDATE = "pi", True


real_check = updater.check


def check(force=False):
    time.sleep(.1)
    return {"available": True, "tag": "v9.9.9"}


updater.check, updater.git_checkout, updater._run = check, lambda: False, lambda *a: runs.append(a)


def press():
    try:
        updater.start("latest", None)
    except ValueError as e:
        said.append(str(e))


ts = [threading.Thread(target=press) for _ in range(3)]
[t.start() for t in ts]
[t.join() for t in ts]
ok("only one update runs", (len(runs), said) == (1, ["An update is already running"] * 2), (len(runs), said))

# ------------------------------------------------------------ an answer that breaks off
srv = socket.create_server(("127.0.0.1", 0))
answers = [b"HTTP/1.1 200 OK\r\nContent-Length: 100\r\n\r\nhalf", b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n100\r\nabc", b"nonsense\r\n\r\n"]


def serve():
    for a in answers:
        c, _ = srv.accept()
        c.recv(9999)
        c.sendall(a)
        c.close()


threading.Thread(target=serve, daemon=True).start()
for a in answers:
    try:
        got = updater._get(f"http://127.0.0.1:{srv.getsockname()[1]}/", 5)
    except ValueError as e:
        got = str(e)
    except Exception as e:
        got = e
    ok(f"answer {a[-12:]!r}: said in words", str(got).startswith(("GitHub not reachable", "The connection to GitHub was interrupted")), repr(got))
real_get = updater._get
for a in (b"<html>Sign in to the guest network</html>", b'[{"name": "v9.', b'{"message": "hello"}'):
    updater._get = lambda *x, **k: a
    got = real_check(force=True)
    ok(f"tags {a[:12]!r}: said in words", got["error"].startswith("The connection to GitHub was interrupted") and not got["available"], got)
updater._get = real_get
shutil.rmtree(root, ignore_errors=True)

done()
