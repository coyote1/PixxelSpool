"""Several spools marked as dried by mistake and undone: the drying clock goes on where it was. It counts slower in a dry place and
stands in a can, so it cannot be worked out again from the day the spool was opened."""
from datetime import date, timedelta
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, drying, main, settings

begin(update_check=False)
web = Client(main.app)
day = lambda n: (date.today() - timedelta(days=n)).isoformat()
with db.session() as c:
    petg = c.execute("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name LIKE 'PETG%' LIMIT 1").fetchone()[0]


def clock(i: int):
    """(days counted, is drying suggested)"""
    with db.session(write=True) as c:
        listed = [s["id"] for s in drying.drying(c, settings.load())]
        return c.execute("SELECT exposure FROM spools WHERE id = ?", (i,)).fetchone()[0], i in listed


canned = new_spool(petg, opened_at=day(60), exposure=3, exposure_day=day(0), exposure_since=day(60))
old = new_spool(petg, opened_at=day(60), exposure=50, exposure_day=day(0), exposure_since=day(60))
ok("before", (clock(canned), clock(old)) == ((3, False), (50, True)), (clock(canned), clock(old)))
r = web.post("/api/spools/bulk", json={"ids": [canned, old], "action": "dried"}).json()
ok("dried: from the start", (clock(canned), clock(old)) == ((0, False), (0, False)), (clock(canned), clock(old)))
u = web.post("/api/spools/bulk/undo", json={"token": r["undo_token"]}).json()
ok("undone", u["done"] == 2, u)
ok("the clock is where it was", (clock(canned), clock(old)) == ((3, False), (50, True)), (clock(canned), clock(old)))
done()
