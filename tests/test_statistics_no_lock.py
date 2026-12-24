"""Working out the statistics does not keep others from writing, also with a price per kWh; missing costs are still filled in."""
import json
from helper import begin, done, new_spool, ok
from filament_tool import amsdry, db, settings, stats

begin()
s = new_spool(price=20, remain_pct=50)
settings.save({**settings.load(), "kwh_price": 0.3})
with db.session() as c:
    for n in range(20):
        c.execute("INSERT INTO prints (task,name,state,grams,detail,kwh,power_cost) VALUES (?,'x','finish',100,?,?,?)",
                  (f"k{n}", json.dumps([{"spool_id": s, "grams": 100}]), .5, None if n < 2 else .15))
o = amsdry.overview
seen = []


def mid(*a, **k):  # in the middle of it another one writes
    x = db.connect()
    x.execute("PRAGMA busy_timeout=200")
    try:
        x.execute("BEGIN IMMEDIATE")
        x.rollback()
        seen.append("free")
    except Exception as e:
        seen.append(str(e))
    finally:
        x.close()
    return o(*a, **k)


amsdry.overview = mid
for n in ("costs filled in", "nothing to fill in"):
    with db.session() as c:
        stats.overview(c)
    ok(n + ": others can write", seen[-1] == "free", seen[-1])
with db.session() as c:
    r = c.execute("SELECT COUNT(*), SUM(power_cost), SUM(cost) FROM prints WHERE power_cost IS NOT NULL AND cost IS NOT NULL").fetchone()
ok("costs are there", r[0] == 20 and round(r[1], 2) == 3 and round(r[2], 2) == 40, tuple(r))

done()
