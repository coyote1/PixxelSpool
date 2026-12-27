"""Large answers are sent packed, the settings are read once per state of their file, and a spool deleted meanwhile does not break the plan."""
import gzip
import json
import os

from helper import Client, begin, done, new_spool, ok
from filament_tool import db, main, settings, tidying

begin()
c = Client(main.app)
PACK = {"accept-encoding": "gzip, deflate"}

# --- packed
plain, packed = c.request("GET", "/api/products"), c.request("GET", "/api/products", headers=PACK)
head = packed.headers
ok("a large answer is packed", head.get("content-encoding") == "gzip" and len(packed.content) < len(plain.content) / 3, head)
ok("with the same content", gzip.decompress(packed.content) == plain.content)
ok("only for a browser that takes it", "content-encoding" not in plain.headers)
ok("a small one stays as it is", "content-encoding" not in c.request("GET", "/api/credits", headers=PACK).headers)
for path in ("/", "/static/app.js", "/static/style.css"):
    a, b = c.request("GET", path), c.request("GET", path, headers=PACK)
    h = b.headers
    ok(f"{path} packed, same content", h.get("content-encoding") == "gzip" and gzip.decompress(b.content) == a.content, h)
    again = c.request("GET", path, headers={**PACK, "if-none-match": h["etag"]})
    ok(f"{path} again: nothing sent", again.status_code == 304 and not again.content, again.status_code)
    ok(f"{path} not mixed up with the plain one", c.request("GET", path, headers={"if-none-match": h["etag"]}).status_code == 200)

# --- settings
a = settings.load()
a["cabinets"].append("mine")
ok("everybody gets a copy of their own", "mine" not in settings.load()["cabinets"] and "mine" not in db.cabinets())
b = db.cabinets()
b.clear()
ok("also of a single one", db.cabinets())
stamp = settings.PATH.stat().st_mtime_ns
for cur in ("USD", "GBP", "CZK", "CHF"):
    settings.save({"currency": cur})
    os.utime(settings.PATH, ns=(stamp, stamp))       # a clock that does not tell the changes apart
    ok(f"a change counts at once: {cur}", settings.load()["currency"] == cur == settings.one("currency"))
data = json.loads(settings.PATH.read_text())
settings.PATH.write_text(json.dumps({**data, "currency": "USD", "monthly_budget": 12}))
ok("a file changed from outside too", settings.load()["currency"] == "USD")

# --- the plan
with db.session() as conn:
    slots = tidying.free_slots_ordered(conn)
sids = [new_spool(slot_id=s, in_cabinet=1) for s in (slots[0], slots[5], slots[-1])]
real = tidying.plan_moves
for mode in ("sort", "zones"):
    def late(conn, target):
        with db.session(write=True) as other:
            other.execute("DELETE FROM events")
            other.execute("DELETE FROM spools WHERE id = ?", (sids.pop(),))
        return real(conn, {**target, 999: slots[2]})
    tidying.plan_moves = late
    r = c.get(f"/api/reorg?mode={mode}")
    ok(f"a spool deleted while the plan is made: {mode}", r.status_code == 200, r.text[:120])
done()
