"""Small amounts add up: many prints with a little of a color take off as much as one with all of it."""
from helper import begin, clear, done, new_spool, ok, prints, spool
from filament_tool import db, stats

begin()
for grams, n in ((0.4, 100), (10.4, 50), (12.6, 50)):
    clear()
    s = new_spool(remain_pct=100, ams_bound=1)
    for i in range(n):
        with db.session(write=True) as c:
            stats.record_print(c, f"{i}|2026-12-01", "x", "finish", [{"spool_id": s, "slot": "AMS 1 · Slot 1", "grams": grams}])
    ok(f"{n} prints with {grams} g", abs((100 - spool(s)["remain_pct"]) * 10 - grams * n) < .1, spool(s))
    for p in prints():      # taken back one by one
        with db.session(write=True) as c:
            stats.set_usage(c, p["id"], [])
    ok("... and back", abs(spool(s)["remain_pct"] - 100) < .01, spool(s))
clear()
s = new_spool(remain_pct=1, ams_bound=1)
with db.session(write=True) as c:
    stats.record_print(c, "1|2026-12-01", "x", "finish", [{"spool_id": s, "slot": "AMS 1 · Slot 1", "grams": 9.9}])
ok("a tenth of a gram left is empty", spool(s)["remain_pct"] == 0, spool(s))
done()
