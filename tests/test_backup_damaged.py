"""The database is damaged (a dying memory card) and nobody has noticed yet: the nightly backups must not replace the good ones, here
and on the network share, and the bell says it."""
import datetime as dt
import sqlite3
from helper import begin, clear, done, new_spool, ok
from filament_tool import daily_backup, db, offsite

begin(update_check=False)
now = [dt.date(2026, 12, 1)]


class Day(dt.date):
    @classmethod
    def today(cls):
        return now[0]


class Share:
    files: dict = {}
    list = lambda self: list(self.files)
    put = lambda self, name, data: self.files.__setitem__(name, data)
    rename = lambda self, old, new: self.files.__setitem__(new, self.files.pop(old))
    remove = lambda self, name: self.files.pop(name)
    ensure_dir = close = lambda self: None


class Now(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(*now[0].timetuple()[:3], 3, 30)


daily_backup.date, offsite.datetime, offsite._connect = Day, Now, lambda c: Share()
offsite.save({"type": "smb", "host": "nas", "share": "x", "keep": 5})
FOLDER = db.DATA_DIR / "backups"


def nights(n: int) -> None:
    for _ in range(n):
        now[0] += dt.timedelta(days=1)
        daily_backup.nightly(10)


def good() -> list:
    return [p.name for p in sorted(FOLDER.glob("inventory-????-??-??.db")) if sound(p)]


def sound(p) -> bool:
    try:
        return sqlite3.connect(p).execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    except sqlite3.DatabaseError:
        return False


def told() -> list:
    with db.session() as c:
        return [r["args"] for r in c.execute("SELECT args FROM notices WHERE key LIKE 'nightly-night:%'")]


for i in range(400):
    new_spool()
nights(20)
ok("a sound database: tidied up as always", len(good()) == 11 and len(Share.files) == 5 and not told(), (good(), list(Share.files), told()))
was, there = good(), set(Share.files)
with db.session() as c:
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    root = c.execute("SELECT rootpage FROM sqlite_master WHERE name = 'spools'").fetchone()[0]
    size = c.execute("PRAGMA page_size").fetchone()[0]
whole = db.DB_PATH.read_bytes()
with open(db.DB_PATH, "r+b") as f:
    f.seek((root - 1) * size)
    f.write(b"\xff" * size)
nights(20)
ok("the good ones stay, however old", set(was) <= set(good()), good())
ok("no damaged one among them", len(list(FOLDER.glob("inventory-????-??-??.db*"))) == len(good()), len(good()))
ok("on the share, too", there <= set(Share.files), list(Share.files))
ok("said", told() and "damaged" in told()[-1] and "damaged" in offsite.failed().get("error", ""), (told()[-1:], offsite.failed()))
db.DB_PATH.write_bytes(whole)
nights(12)
ok("sound again: goes on as before", len(good()) == 11 and len(Share.files) == 5 and not offsite.failed(), (good(), list(Share.files), offsite.failed()))
clear()
done()
