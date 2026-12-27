"""The nightly backup without systemd (Windows, Mac): at 3:30 on a computer that is always on, and every day on a laptop that is
awake for a few hours only. While it sleeps, time.sleep() does not go on."""
import datetime as dt
import time
import types
from helper import begin, done, ok
from filament_tool import daily_backup, db, main, offsite

begin(update_check=False)
now, end, awake, runs = [0.0], [0.0], [None], []


class Over(BaseException):
    pass


class Now(dt.datetime):
    @classmethod
    def now(cls, tz=None):
        return cls.fromtimestamp(now[0], tz)


class Day(dt.date):
    @classmethod
    def today(cls):
        return cls.fromtimestamp(now[0])


def sleep(s: float) -> None:
    while s > 0:
        now[0] += 60
        if awake[0] is None or time.localtime(now[0]).tm_hour in awake[0]:
            s -= 60
        if now[0] >= end[0]:
            raise Over


main.time = types.SimpleNamespace(sleep=sleep, time=lambda: now[0])
main.datetime, daily_backup.date, offsite.run = Now, Day, lambda *a, **k: None
real = daily_backup.nightly
daily_backup.nightly = lambda keep: runs.append(Now.now()) or real(keep)


def days(n: int, hours=None) -> list:
    """n days from 18:00 on. hours: when the computer is awake, None: always."""
    runs.clear()
    for f in (db.DATA_DIR / "backups").glob("*"):
        f.unlink()
    now[0] = dt.datetime(2026, 12, 28, 18, 0).timestamp()
    end[0], awake[0] = now[0] + n * 86400, hours
    try:
        main._daily_backups()
    except Over:
        pass
    return [f"{t:%d %H:%M}" for t in runs]


got = days(5)
ok("always on: at 3:30", got[2:] == ["30 03:30", "31 03:30", "01 03:30", "02 03:30"], got)
got = days(8, range(18, 21))
ok("a laptop awake from 18 to 21 h: every day", [x[:2] for x in got] == ["28", "29", "30", "31", "01", "02", "03", "04"], got)
done()
