"""The number of questions to the database does not grow with the spools and prints; shopping list and usage are what a plain count gives."""
import json, random
from datetime import datetime, timedelta
from helper import begin, clear, done, ok, printer, watcher
from filament_tool import db, insights, settings, shoplist
from filament_tool.api import hass

begin()
random.seed(5)


def fill(k):
    clear()
    now = datetime.now()
    with db.session(write=True) as c:
        ps = random.sample([r[0] for r in c.execute("SELECT id FROM products")], 250)
        c.executemany("INSERT INTO spools (id,product_id,status,weight_g,remain_pct) VALUES (?,?,?,1000,?)",
                      [(i, random.choice(ps), random.choice(["empty", "empty", "stored", "in_use"]),
                        random.choice([None, 0, 5, 10, 15, 16, 60, 100])) for i in range(1, 100 * k)])
        for n in range(200 * k):
            d = [{"slot": "S", "spool_id": random.choice([None, random.randint(1, 110 * k)]),
                  "grams": random.choice([0, None, round(random.random() * 90, 1)])} for _ in range(random.randint(0, 4))]
            for x in d:
                if not x["spool_id"] and random.random() < .5:
                    x["product_id"] = random.choice(ps)
            c.execute("INSERT INTO prints (ts,task,name,state,grams,detail) VALUES (?,?,'x','finish',?,?)",
                      ((now - timedelta(minutes=random.randint(0, 2000 * 60))).strftime("%Y-%m-%d %H:%M:%S"), f"i{n}",
                       random.choice([None, 50.5]), json.dumps(d)))


settings.save({**settings.load(), "low_remain_pct": 15, "update_check": False})


class Request:
    headers = {}
    cookies = {}


def asks():
    n = [0]
    o = db.connect
    def con(*a, **k):
        c = o(*a, **k)
        c.set_trace_callback(lambda s: n.__setitem__(0, n[0] + 1))
        return c
    p = printer()
    p.state["detail"] = ""
    watcher()
    db.connect = con
    try:
        hass.ha_state(Request())
    finally:
        db.connect = o
    return n[0]


fill(1)
asks()
a = asks()
fill(6)
asks()
b = asks()
ok("/api/ha/state: questions with 100 and 600 spools", b <= a + 15, (a, b))
with db.session() as c:
    sps = [dict(r) for r in c.execute("SELECT id,product_id,status,remain_pct FROM spools")]
    of = {s["id"]: s["product_id"] for s in sps}
    st = settings.load()
    got = shoplist.shopping(c, st)
    here = [s for s in sps if s["status"] != "empty"]
    low = lambda s: s["remain_pct"] is not None and s["remain_pct"] <= 15
    want = {s["product_id"] for s in here if low(s)} - {s["product_id"] for s in here if not low(s)}
    ok("running low", sorted(x["product_id"] for x in got["low"]) == sorted(want) and len(want) > 2, len(want))
    ok("used up", {x["id"] for x in got["used_up"]} == {s["product_id"] for s in sps} - {s["product_id"] for s in here}
       and len(got["used_up"]) > 2, len(got["used_up"]))
    since = (datetime.now() - timedelta(days=60)).strftime("%Y-%m-%d")
    per = {}
    for r in c.execute("SELECT ts,detail FROM prints ORDER BY ts"):
        for d in json.loads(r["detail"]) if r["ts"][:10] >= since else []:
            pid = of.get(d["spool_id"]) if d["spool_id"] else d.get("product_id")
            if pid:
                per[pid] = per.get(pid, 0) + (d["grams"] or 0)
    u = insights.consumption(c)
    ok("usage per day", u["rate"] == {str(k): round(v / u["rate_days"], 2) for k, v in per.items() if v > 0} and len(per) > 20,
       len(per))
    ok("spools are found by their colour", any("spools_product" in str(tuple(r))
                                               for r in c.execute("EXPLAIN QUERY PLAN SELECT 1 FROM spools WHERE product_id = 1")))

done()
