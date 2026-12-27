"""A server in UTC (Docker without a time zone): the user's day has begun, the server's has not. Everywhere else tomorrow stays the future."""
import os
import time
from datetime import timezone
from helper import Client, begin, done, ok
from filament_tool import db, main

begin()
c = Client(main.app)
sid = c.post("/api/spools/manual", json={"product_id": 1, "reserve": True}).json()["id"]
real = db.datetime


def at(zone, *when):
    """The server's clock stands at this UTC time, in this zone."""
    os.environ["TZ"] = zone
    time.tzset()

    class Clock(real):
        @classmethod
        def now(cls, tz=None):
            t = real(*when, tzinfo=timezone.utc)
            return t.astimezone(tz) if tz else t.astimezone().replace(tzinfo=None)
    db.datetime = Clock


def opened(day):
    return c.patch(f"/api/spools/{sid}", json={"opened_at": day}).status_code


if hasattr(time, "tzset"):
    at("UTC", 2026, 12, 31, 23, 30)
    ok("in UTC it may be the new year at home already", db.latest_day().isoformat() == "2027-01-01")
    ok("and a spool can be opened on it", opened("2027-01-01") == 200)
    ok("two days ahead is the future", opened("2027-01-02") >= 400)
    at("Europe/Berlin", 2026, 12, 31, 12, 0)
    ok("with a time zone only today counts", db.latest_day().isoformat() == "2026-12-31" and opened("2027-01-01") >= 400)
db.datetime = real
done()
