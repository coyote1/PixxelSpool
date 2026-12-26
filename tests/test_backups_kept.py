"""Nightly backups are deleted after the keep days, but never all at once: the newest stay after a long break or a jump
of the server's clock."""
import datetime as dt
from helper import begin, done, ok
from filament_tool import daily_backup, db

begin(update_check=False)
now = [dt.date(2026, 12, 31)]


class Day(dt.date):
    @classmethod
    def today(cls):
        return now[0]


daily_backup.date = Day
folder = db.DATA_DIR / "backups"
folder.mkdir(exist_ok=True)
names = lambda: sorted(p.name[10:20] for p in folder.glob("inventory-????-??-??.db"))


def fill(until, n):
    for p in folder.glob("inventory-*"):
        p.unlink()
    for k in range(n):
        (folder / f"inventory-{until - dt.timedelta(days=k):%Y-%m-%d}.db").write_bytes(b"x")


fill(dt.date(2026, 12, 30), 40)
daily_backup.run(30)
ok("every night: 30 days back", names()[0] == "2026-12-01" and len(names()) == 31, names()[:2])
fill(dt.date(2026, 12, 30), 40)
daily_backup.run(3)
ok("every night: 3 days back", names() == ["2026-12-28", "2026-12-29", "2026-12-30", "2026-12-31"], names())
fill(dt.date(2026, 12, 30), 30)
now[0] = dt.date(2036, 1, 1)
daily_backup.run(30)
ok("ten years ahead: the newest stay", names() == [f"2026-12-{d}" for d in range(25, 31)] + ["2036-01-01"], names())
fill(dt.date(2026, 11, 20), 30)
now[0] = dt.date(2026, 12, 31)
daily_backup.run(30)
ok("off for six weeks: the newest stay", names() == [f"2026-11-{d}" for d in range(15, 21)] + ["2026-12-31"], names())
done()
