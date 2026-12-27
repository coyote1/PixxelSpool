"""An order corrected after its spools came in: another color was in the box than ordered, or more of one than was noted. The spools
that are here count for the order, they are not on their way any more, and they get the price paid."""
from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main

begin()
web = Client(main.app)
a, b, c = [r["id"] for r in db.connect().execute("SELECT id FROM products WHERE sold_as IS NULL OR sold_as = '' ORDER BY id LIMIT 3")]


def order(*pids):
    with db.session(write=True) as conn:        # what is here came long before
        conn.execute("UPDATE spools SET created_at = datetime(created_at, '-9 days')")
    for p in pids:
        web.post("/api/shoplist", json={"product_id": p, "on": True, "qty": 1})
    oid = web.post("/api/orders", json={"items": [{"id": p, "qty": 1, "total": 20} for p in pids], "credits_earned": 30}).json()["order"]["id"]
    return oid


def came(pid, oid=None, **k):
    sid = new_spool(product_id=pid, **k)
    with db.session(write=True) as conn:
        conn.execute("UPDATE spools SET created_at = datetime('now', 'localtime'), order_id = ?, price = ? WHERE id = ?", (oid, 20 if oid else None, sid))
    return sid


def edit(oid, change):
    opened = web.get(f"/api/orders/{oid}/lines").json()["lines"]
    r = web.patch(f"/api/orders/{oid}", json={"items": change([{k: x[k] for k in ("id", "qty", "total", "refill")} for x in opened]), "was": opened})
    return r.status_code


noted = lambda: [x["id"] for x in web.get("/api/insights").json()["shopping"]["noted"] if x["state"] != "ordered"]
way = lambda oid: {x["id"]: x["qty"] for x in web.get("/api/insights").json()["shopping"]["noted"] if x["order"] == oid}
arrived = lambda oid: {x["id"]: x["arrived"] for x in web.get(f"/api/orders/{oid}/lines").json()["lines"]}
price = lambda sid: db.connect().execute("SELECT price FROM spools WHERE id = ?", (sid,)).fetchone()[0]
due = lambda oid: next(o for o in web.get("/api/orders").json()["orders"] if o["id"] == oid).get("credits_due")

# a and b ordered, a and c in the box
o = order(a, b)
came(a, o)
wrong = came(c)
ok("b is still on its way", way(o) == {b: 1} and not due(o), way(o))
web.post("/api/shoplist", json={"product_id": c, "on": True, "qty": 1})      # the window offers the colors of the shopping list
ok("b becomes c", edit(o, lambda ls: [x for x in ls if x["id"] != b] + [{"id": c, "qty": 1, "total": 24, "refill": False}]) == 200)
ok("c is here, not on its way", way(o) == {} and arrived(o) == {a: 1, c: 1}, (way(o), arrived(o)))
ok("b is to be bought again, c is not", noted() == [b], noted())
ok("c knows its order", db.connect().execute("SELECT order_id FROM spools WHERE id = ?", (wrong,)).fetchone()[0] == o)
ok("c has the price paid, the credits count down", price(wrong) == 24 and due(o), (price(wrong), due(o)))

# the number: one noted, two in the box, three bought
o = order(b)
came(b, o)
second = came(b)
ok("one becomes three", edit(o, lambda ls: [{**ls[0], "qty": 3, "total": 60}]) == 200)
ok("two are here, one is on its way", way(o) == {b: 1} and arrived(o) == {b: 2} and price(second) == 20, (way(o), arrived(o), price(second)))
ok("fewer than are here: refused", edit(o, lambda ls: [{**ls[0], "qty": 1, "total": 20}]) >= 400)

# the same color as a spool and as a refill: the one more costs the average, like the others
web.post("/api/shoplist", json={"product_id": c, "on": True, "qty": 3})
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET created_at = datetime(created_at, '-9 days')")
o = web.post("/api/orders", json={"items": [{"id": c, "qty": 1, "total": 20}, {"id": c, "qty": 1, "total": 10, "refill": True}]}).json()["order"]["id"]
both, more = [came(c, o), came(c, o)], came(c)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET price = 15 WHERE id IN (?, ?)", both)
ok("two refills, not one", edit(o, lambda ls: [ls[0], {**ls[1], "qty": 2, "total": 20}]) == 200 and way(o) == {}, way(o))
ok("all three add up to what was paid", abs(sum(price(x) for x in (*both, more)) - 40) < 0.01, [price(x) for x in (*both, more)])

# a spool that came with another order, before spools knew theirs: it stays there
first, later = order(a), order(a)
came(a, first)
old = came(a)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET price = 20, created_at = datetime(created_at, '+2 seconds') WHERE id = ?", (old,))
way(later)
ok("both orders are in", way(first) == {} and way(later) == {} and arrived(later) == {a: 1}, (way(first), way(later), arrived(later)))
ok("the first becomes two", edit(first, lambda ls: [{**ls[0], "qty": 2, "total": 40}]) == 200)
ok("one is on its way, the other spool is not taken", way(first) == {a: 1} and db.connect().execute("SELECT order_id FROM spools WHERE id = ?", (old,)).fetchone()[0] is None, way(first))

# a spool noted as not ordered counts for none, a color that is not here is on its way
o = order(a)
came(c, not_ordered=1)
ok("c added", edit(o, lambda ls: ls + [{"id": c, "qty": 1, "total": 20, "refill": False}]) == 200)
ok("both are on their way", way(o) == {a: 1, c: 1}, way(o))
done()
