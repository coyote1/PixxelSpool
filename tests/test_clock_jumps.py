"""The server's clock is wrong for a while (a Raspberry Pi has none of its own: 1970 or an old day until the network
answers, or far ahead): the drying clock survives it."""
import datetime as dt
from helper import begin, done, new_spool, ok
from filament_tool import db, drying, settings

begin(update_check=False)
now = [dt.date(2026, 12, 20)]


class Day(dt.date):
    @classmethod
    def today(cls):
        return now[0]


drying.date = Day


def days(i, *day):
    now[0] = dt.date(*day)
    with db.session(write=True) as c:
        drying.tick_exposure(c, settings.load())
        return c.execute("SELECT exposure FROM spools WHERE id = ?", (i,)).fetchone()[0]


def opened(day):
    i = new_spool(remain_pct=80)
    with db.session(write=True) as c:
        c.execute("UPDATE spools SET opened_at = ?, exposure = NULL, exposure_day = NULL, exposure_since = NULL WHERE id = ?", (day, i))
    return i


a = opened("2026-12-18")
ok("counted day by day", (days(a, 2026, 12, 20), days(a, 2026, 12, 31)) == (2, 13))
ok("1970: nothing is counted", days(a, 1970, 1, 1) == 13)
ok("the right time again: goes on as before", (days(a, 2026, 12, 31), days(a, 2027, 1, 3)) == (13, 16), days(a, 2027, 1, 3))
days(a, 2036, 1, 1)
ok("ten years ahead and back: not longer than it is open", (days(a, 2027, 1, 3), days(a, 2027, 1, 4)) == (16, 17))
b = opened("2027-01-02")
ok("first seen while the clock is wrong", (days(b, 1970, 1, 1), days(b, 2027, 1, 4)) == (None, 2))
done()
