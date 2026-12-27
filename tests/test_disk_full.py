"""The disk is full: what was there stays, no half file is left, the message says why, and a print is booked as soon as there is room."""
import asyncio
import builtins
import errno
import sqlite3
import zipfile
from pathlib import Path
from helper import DATA, Client, begin, clear, done, new_spool, notes, ok, print_file, printer, prints, put_in, report, spool, tray, unit, watcher
from filament_tool import archive, daily_backup, db, guard, invoice, jsonfile, main, offsite, scanning, settings, stats, timelapse, updater
from filament_tool.api import backups, check3mf, control, orders

begin(low_remain_pct=9, update_check=False, archive=True)
folder, api = Path(DATA), Client(main.app)
real_connect, real_open, real_bytes = db.connect, builtins.open, Path.write_bytes


class Half:
    """A file that takes half of what is written into it."""
    def __init__(self, f):
        self.f = f

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()

    def __getattr__(self, name):
        return getattr(self.f, name)

    def write(self, data):
        self.f.write(data[:len(data) // 2])
        self.f.flush()
        raise OSError(errno.ENOSPC, "No space left on device")


def full_open(file, mode="r", *a, **k):
    f = real_open(file, mode, *a, **k)
    return Half(f) if set(mode) & set("wax+") else f


def full_bytes(self, data):
    with full_open(self, "wb") as f:
        f.write(data)


def full_connect(path=None):
    c = real_connect(path)
    c.execute(f"PRAGMA max_page_count = {c.execute('PRAGMA page_count').fetchone()[0]}")       # SQLite then says: database or disk is full
    return c


def disk(full: bool) -> None:
    builtins.open, Path.write_bytes, db.connect = (full_open, full_bytes, full_connect) if full else (real_open, real_bytes, real_connect)


def files() -> dict:
    return {str(p.relative_to(folder)): p.read_bytes() for p in folder.rglob("*") if p.is_file() and p.parent.name != "logs" and not p.name.startswith("inventory.db")}


def said(call, *a) -> str:
    try:
        return repr(call(*a))
    except Exception as e:
        return db.FULL if db.disk_full(e) or db.FULL in str(e) else repr(e)


# ------------------------------------------------------------ files
pdf = b"%PDF-1.4 " + b"x" * 5000
before = files()
disk(True)
r = api.put("/api/settings", json={"low_remain_pct": 20})
got = {"3MF check": said(check3mf._tmf_keep, b"x" * 5000), "invoice": said(invoice.stage, pdf), "invoice of a backup": said(invoice.put_back, "invoices/20250101.pdf", pdf)}
sha = archive.keep(print_file().getvalue(), "x.gcode.3mf")
stats.save_thumb("t9", "x", b"p" * 900, b"p" * 90)
timelapse._keep("p1", 1.0, [{"name": "a.mp4", "size": 1}])
disk(False)
ok("settings: a clear message", (r.status_code, r.json()["error"]) == (507, db.FULL), (r.status_code, r.text))
for name, text in got.items():
    ok(f"{name}: says so", text == db.FULL, text)
ok("print archive: not kept", sha is None, sha)
ok("the list of the timelapses is there all the same", timelapse._known("p1")["videos"] == [{"name": "a.mp4", "size": 1}])
now = files()
ok("nothing half, nothing left over, the old files as they were", now == before, {k: len(v) for k, v in now.items() if before.get(k) != v})
ok("room again: saved", api.put("/api/settings", json={"low_remain_pct": 20}).status_code == 200 and settings.load()["low_remain_pct"] == 20)

settings.save({"orders": [{"id": "20250101", "date": "2025-01-01", "items": [], "total": 5}]})


class Upload:
    async def body(self):
        return pdf


attach = lambda: asyncio.run(orders.order_invoice_unread("20250101", Upload()))
real_write = jsonfile.write
Path.write_bytes = full_bytes
jsonfile.write = lambda path, *a, **k: full_bytes(path, b"") if path.suffix == ".pdf" else real_write(path, *a, **k)       # room for the settings only
text = said(attach)
jsonfile.write, Path.write_bytes = real_write, real_bytes
ok("no room for an order's invoice: the order does not say it has one", text == db.FULL and not settings.load()["orders"][0].get("invoice"), (text, settings.load()["orders"]))
attach()
ok("with room: it has one", settings.load()["orders"][0]["invoice"] and invoice.path("20250101").read_bytes() == pdf)

# ------------------------------------------------------------ database and backups
ok("SQLite's words for it", db.disk_full(sqlite3.OperationalError("database or disk is full")) and not db.disk_full(sqlite3.OperationalError("database is locked"))
   and not db.disk_full(OSError(errno.ENOENT, "x")))
ok("a folder that can only be read is named, another file is not", db.cannot_write(sqlite3.OperationalError("attempt to write a readonly database")) == db.LOCKED
   and db.cannot_write(OSError(errno.EACCES, "x", str(db.DATA_DIR / "settings.json"))) == db.LOCKED and not db.cannot_write(OSError(errno.EACCES, "x", "/elsewhere"))
   and db.cannot_write(sqlite3.OperationalError("database or disk is full")) == db.FULL and not db.cannot_write(sqlite3.OperationalError("database is locked")))


def full_disk(conn, *a):       # what SQLite does: the transaction is over, with all savepoints
    conn.rollback()
    raise sqlite3.OperationalError("database or disk is full")


clear()
real_scan, scanning.handle_scan = scanning.handle_scan, full_disk
with db.session() as conn:
    text = said(lambda: scanning.batch_preview(conn, {"uid": "AA", "tray_uid": "AB" * 16}))
scanning.handle_scan = real_scan
ok("scanned into the list: says so", text == db.FULL, text)

real_fill, stats.fill_costs = stats.fill_costs, full_disk
r = api.get("/api/stats")
stats.fill_costs = real_fill
ok("the statistics can still be read", r.status_code == 200 and "stock" in r.json(), r.text[:200])


class Stop(sqlite3.Connection):
    def backup(self, *a, **k):
        raise sqlite3.OperationalError("database or disk is full")


def stop_connect(path=None):
    c = sqlite3.connect(str(path or db.DB_PATH), factory=Stop)
    c.row_factory = sqlite3.Row
    return c


class NoCopy:           # sqlite3 of updater.py before it used db.copy_to
    connect = staticmethod(lambda p: sqlite3.connect(p, factory=Stop))


updater.sqlite3 = NoCopy
db.connect = stop_connect
before = files()
for name, call in (("nightly copy", daily_backup.run), ("copy before an update", lambda: updater._backup_db("update-9.9.9")), ("download", lambda: backups._backup_zip(0)),
                   ("ZIP for the network share", offsite.make_zip)):
    text = said(call)
    ok(f"{name}: says so", text == db.FULL, text)
r = api.get("/api/backup/download")
db.connect = real_connect
ok("download: a clear message", (r.status_code, r.json()["error"]) == (507, db.FULL), (r.status_code, r.text[:200]))
ok("no copy that is none", files() == before and not db.list_backups(), sorted(set(files()) - set(before)))

real_run, sent = daily_backup.run, []
offsite.run = lambda force=False: sent.append(1) or {"ok": True}


def no_room(*a, **k):
    raise OSError(errno.ENOSPC, "No space left on device")


daily_backup.run = no_room
for _ in range(2):
    res = daily_backup.nightly()
ok("no room for tonight's copy: the network share gets its own", res == ("", {"ok": True}) and len(sent) == 2, (res, sent))
ok("told once", notes() == [("Nightly backup failed: {0}", [db.FULL])], notes())
daily_backup.run = real_run

# ------------------------------------------------------------ restoring a backup
clear()
[new_spool() for _ in range(3)]
z = backups._backup_zip(0)
with zipfile.ZipFile(z) as f:
    old = {n: f.read(n) for n in ("inventory.db", "settings.json")}
Path(z).unlink()
clear()
settings.save({"low_remain_pct": 33})


def left() -> tuple:
    with db.session() as c:
        return c.execute("SELECT COUNT(*) FROM spools").fetchone()[0], settings.load()["low_remain_pct"]


real_restore, real_usage = settings.restore, backups.shutil.disk_usage
settings.restore = no_room
text = said(backups._restore, old)
settings.restore = real_restore
ok("full after the database was replaced: all as before", (text, left()) == (db.FULL, (0, 33)), (text, left()))
backups.shutil.disk_usage = lambda p: real_usage(p)._replace(free=100_000)
n = len(db.list_backups())
text = said(backups._restore, old)
backups.shutil.disk_usage = real_usage
ok("too little room: not even begun", (text, left(), len(db.list_backups())) == (db.FULL, (0, 33), n), (text, left()))
ok("with room: restored", backups._restore(old)["ok"] and left() == (3, 20), left())

# ------------------------------------------------------------ a print ends
control.queue_tried = lambda *a: None
S = "AMS 1 · Slot 1"
for state, rest in (("FINISH", 80), ("FAILED", 88)):
    clear()
    p, w = printer("p1"), watcher()
    s = new_spool(remain_pct=100)
    p.file_weights = {S: 200}
    job = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", mapping=[0], plate_idx=1)
    report(p, gcode_state="IDLE", ams=unit(tray(0), {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1"))
    w.check()
    put_in(S, s)
    report(p, gcode_state="PREPARE", mc_percent=0, **job)
    w.check()
    report(p, gcode_state="RUNNING", mc_percent=60)
    w.check()
    real_record = stats.record_print

    def no_record(*a, **k):
        raise sqlite3.OperationalError("database or disk is full")
    stats.record_print = no_record
    report(p, gcode_state=state, mc_percent=100 if state == "FINISH" else 60)
    for _ in range(3):
        w.check()
    ok(f"{state}: not booked yet, nothing said yet", not prints() and not notes() and spool(s)["remain_pct"] == 100, (prints(), notes()))
    stats.record_print = real_record
    for _ in range(3):
        w.check()
    ok(f"{state}: booked once there is room, and told once", len(prints()) == 1 and len(notes()) == 1 and spool(s)["remain_pct"] == rest, (prints(), notes(), spool(s)))

# ------------------------------------------------------------ the start
guard._write(guard.GUARD, {"from": "1.0.0", "to": guard._version_on_disk(), "starts": 0})
real_text = Path.write_text
Path.write_text = no_room
try:
    text = said(guard.on_start)
finally:
    Path.write_text = real_text
ok("a start after an update that cannot be counted goes on", text == "None" and not list(folder.glob("*.tmp")), text)

done()
