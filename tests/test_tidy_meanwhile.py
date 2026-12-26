"""Another device deletes a spool while the plan for tidying up is worked out: the plan comes all the same, without it. Or it puts one
into the reserve before the emptied storage is confirmed: the others are noted all the same."""
from helper import Client, begin, done, ok

begin()
from filament_tool import db, tidying
from filament_tool.main import app

c = Client(app)
with db.session() as conn:
    colors = [r[0] for r in conn.execute("SELECT id FROM products WHERE in_catalog = 1 ORDER BY id DESC LIMIT 5")]
ids = [c.post("/api/spools/manual", json={"product_id": p}).json()["id"] for p in colors]
layout = tidying.tidy_layout


def meanwhile(*a, **k):
    out = layout(*a, **k)
    if ids:
        c.delete(f"/api/spools/{ids.pop()}")
    return out


tidying.tidy_layout = meanwhile
r = c.get("/api/tidy?by=line")
ok("the plan", r.status_code == 200 and len(r.json()["target"]) == 4, r.text[:200])
with db.session() as conn:
    places = lambda: [conn.execute("SELECT in_cabinet FROM spools WHERE id = ?", (i,)).fetchone()[0] for i in ids]
    tidying.tidy_layout = layout
    c.post(f"/api/spools/{ids[1]}/reserve")
    was = places()
    r = c.post("/api/spools/moves", json={"moves": [{"id": i, "reserve": True} for i in ids]})
    ok("one is in the reserve already: the others follow", 0 in was and 1 in was and r.status_code == 200 and not any(places()), (was, r.text[:200], places()))
    r = c.post("/api/spools/moves", json={"moves": [{"id": i, "reserve": True} for i in ids]})
    ok("sent once more: no error", r.status_code == 200 and not any(places()), r.text[:200])
done()
