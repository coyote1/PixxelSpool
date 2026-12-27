"""What is told once a day comes in the morning, not at midnight: humidity, drying, a failed nightly backup."""
import datetime as dt
from helper import begin, done, new_spool, ok, watcher
from filament_tool import daily_backup, db, drying, push, watcher as watching

begin(update_check=False)
now = [dt.datetime(2026, 12, 31, 23, 59)]


class Now(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(*now[0].timetuple()[:6])


class Day(dt.date):
    @classmethod
    def today(cls):
        return now[0].date()


watching.datetime, watching.date, daily_backup.date = Now, Day, Day
sent = []
push.notify = lambda kind, title, *a, **k: sent.append(title)
w = watcher()
w.get_ha = lambda: type("HA", (), {"state": {"climate": {"live": {"hum": 60, "max_hum": 50}}}})()
drying.drying = lambda conn, st: [{"id": i, "opened_at": "2026-01-01", "dried_at": None, "color_name": "x", "line_name": "y", "remain_pct": 50}] if now[0].year > 2026 else []
i = new_spool(remain_pct=50)


def at(*t):
    now[0] = dt.datetime(*t)
    sent.clear()
    w._climate(); w._nightly()
    if w._last_daily != watching._morning_day():
        w._stock(); w._last_daily = watching._morning_day()
    return list(sent)


HUM, DRY, BACK = "Cabinet {0}: humidity {1} % (limit {2} %)", "Drying recommended: {0}", "Nightly backup failed: {0}"
ok("the evening before: humidity", at(2026, 12, 31, 23, 59) == [HUM], sent)
ok("midnight: nothing", at(2027, 1, 1, 0, 0) == [], sent)


def shown(title):
    with db.session() as c:
        return c.execute("SELECT COUNT(*) FROM notices WHERE title = ? AND hidden = 0", (title,)).fetchone()[0]


def broken(keep):
    raise OSError("no room")


good, daily_backup.run = daily_backup.run, broken
from filament_tool import offsite
offsite.run = lambda *a, **k: None
now[0] = dt.datetime(2027, 1, 1, 3, 30)
sent.clear()
daily_backup.nightly(30)
daily_backup.nightly(30)
ok("the backup fails at night: no push, not in the bell yet", not sent and shown(BACK) == 0, sent)
ok("7:59: nothing", at(2027, 1, 1, 7, 59) == [], sent)
ok("8:00: all three", sorted(at(2027, 1, 1, 8, 0)) == sorted([HUM, BACK, DRY]), sent)
ok("once", at(2027, 1, 1, 8, 1) == [], sent)
daily_backup.nightly(30)
ok("fails again the same day: once a week", at(2027, 1, 1, 9, 0) == [], sent)
now[0] = dt.datetime(2027, 1, 8, 0, 30)
daily_backup.nightly(30)
now[0], daily_backup.run = dt.datetime(2027, 1, 8, 3, 30), good
ok("the next try that night works", daily_backup.nightly(30)[0] == "inventory-2027-01-08.db")
ok("nothing to tell then", BACK not in at(2027, 1, 8, 8, 0), sent)
daily_backup.run = broken
now[0] = dt.datetime(2027, 1, 9, 3, 30)
daily_backup.nightly(30)
ok("the night after fails: told", BACK in at(2027, 1, 9, 8, 0), sent)
done()
