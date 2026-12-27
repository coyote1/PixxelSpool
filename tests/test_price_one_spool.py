"""The price of one spool changed: only its prints are worked out again (all of them held up a small computer for half a
second), and nothing is left over that looking at all prints would still change."""
import json
import random
import types
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main, stats

begin()
c = Client(main.app)
random.seed(3)
spools = [new_spool(random.randint(1, 5)) for _ in range(60)]      # numbers like 5 and 51 among them
with db.session(write=True) as conn:
    for n in range(400):
        used = random.sample(spools + [None], random.randint(1, 3))
        stats.record_print(conn, f"t{n}", "Vase", "finish", [{"spool_id": s, "slot": "A1", "grams": random.choice([0, 7.5, 33.3])} for s in used])
    stats.fill_costs(conn)

read = [0]
stats.json = types.SimpleNamespace(dumps=json.dumps, loads=lambda t: (read.__setitem__(0, read[0] + 1), json.loads(t))[1])
left, most = 0, 0
for n in range(80):
    s, price = random.choice(spools), random.choice([12, 19.99, 30, ""])
    read[0] = 0
    r = c.post(f"/api/spools/{s}/price", json={"price": price})
    if price != "":         # a price taken away looks at all prints (price_gone)
        most = max(most, read[0])
    with db.session(write=True) as conn:
        left += stats.fill_costs(conn)
    if r.status_code != 200:
        left += 1000
ok("nothing left to do after a price", left == 0, left)
ok("only the prints of the spool were read", 0 < most < 200, most)
done()
