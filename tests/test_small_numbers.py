"""Numbers that went wrong in rare cases: electricity price, amounts of a print after a spool is gone, how long the stock lasts,
two windows at once."""
import json
import threading
from datetime import datetime, timedelta

from helper import Client, begin, clear, done, new_spool, ok
from filament_tool import db, main, settings, spoolman, stats

begin()
c = Client(main.app)
db.backup = lambda *a, **k: None


def rows(sql, *a):
    with db.session() as conn:
        return [tuple(r) for r in conn.execute(sql, a).fetchall()]


for text, want in (("0,325", .325), ("2,345", 2.345), ("2.345", 2.345), ("12,5", 12.5), ("", 0)):
    c.put("/api/settings", json={"kwh_price": text})
    ok(f"price per kWh {text!r}", settings.load()["kwh_price"] == want, settings.load()["kwh_price"])
r = c.post(f"/api/spools/{new_spool()}/weigh", json={"net_g": 512.125})
ok("a weight with three places", r.status_code == 200, r.text[:100])

# a print from two spools, one of them deleted since, the amount of the other corrected
clear()
a, b = new_spool(price=20, weight_g=1000), new_spool(price=20, weight_g=1000)
with db.session(write=True) as conn:
    stats.record_print(conn, "t1|x", "P", "finish", [{"spool_id": a, "slot": "AMS A1", "grams": 100}, {"spool_id": b, "slot": "AMS A2", "grams": 50}])
i = rows("SELECT id FROM prints")[0][0]
c.delete(f"/api/spools/{a}")
name = json.loads(rows("SELECT detail FROM prints")[0][0])[0].get("color_name")
r = c.put(f"/api/prints/{i}/usage", json={"rows": [{"spool_id": None, "slot": "AMS A1", "grams": 100}, {"spool_id": b, "slot": "AMS A2", "grams": 55}]})
detail, cost = rows("SELECT detail, cost FROM prints")[0]
ok("the cost of the deleted one stays", cost == 3.1, (r.text[:200], cost))
ok("its color too", name and json.loads(detail)[0].get("color_name") == name, detail)
ok("found by its color", c.get("/api/prints/list?q=" + name).json()["count"] == 1)

# ten days of printing are not three months
clear()
s = new_spool(weight_g=1000)
with db.session(write=True) as conn:
    for n in range(10):
        conn.execute("INSERT INTO prints(ts,task,name,state,grams,detail) VALUES (?,?,?,?,?,?)",
                     (f"{datetime.now() - timedelta(days=n):%Y-%m-%d} 00:00:01", f"r{n}", "n", "finish", 100, json.dumps([{"spool_id": s, "grams": 100, "slot": "A"}])))
st = c.get("/api/stats").json()["stock"]
ok("1000 g in ten days, one spool in stock: less than a month", 0 < st["reach_months"] < 1, st)

# two windows
clear()
DATA = [{"id": n, "filament": {"name": f"Color {n % 7}", "material": "PLA", "color_hex": "ff0000", "weight": 1000, "vendor": {"name": "Eryone"}},
         "remaining_weight": 500, "price": 20} for n in range(1, 31)]
for _ in range(3):
    with db.session(write=True) as conn:
        for t in ("usage", "events", "spools"):
            conn.execute(f"DELETE FROM {t}")
    token, gate = spoolman.load(DATA, "file"), threading.Barrier(2)

    def go():
        gate.wait()
        c.post("/api/spoolman/commit", json={"token": token, "choices": {str(n): "custom" for n in range(1, 31)}, "where": "reserve"})

    t = [threading.Thread(target=go) for _ in range(2)]
    [x.start() for x in t]
    [x.join() for x in t]
    ok("taken over from Spoolman twice at once: every spool once", rows("SELECT COUNT(*), COUNT(DISTINCT import_ref) FROM spools") == [(30, 30)],
       rows("SELECT COUNT(*), COUNT(DISTINCT import_ref) FROM spools"))

clear()
with db.session() as conn:
    tags = [(f"A00-K{n}", x[0]) for n, x in enumerate(conn.execute("SELECT id FROM products LIMIT 3").fetchall())]
    conn.executemany("INSERT INTO tag_map VALUES (?,?)", tags)
c.post("/api/batch/start", json={})
for n, (v, _) in enumerate(tags):
    c.post("/api/simulate", json={"tray_uid": f"{n + 1:032X}", "uid": f"AA00000{n}", "variant_id": v, "weight_g": 1000})
c.post("/api/batch/finish", json={"reserve": True})
c.post("/api/batch/finish", json={"reserve": True})
r = c.post("/api/batch/discard", json={}).json()
ok("finished on two devices: the scans can still be discarded", r.get("deleted") == 3 and rows("SELECT COUNT(*) FROM spools") == [(0,)], r)
done()
