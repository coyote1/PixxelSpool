"""A storage where every slot keeps its color ("lock"): scans that are discarded leave no slot behind that waits for a color
never put there. A slot kept for the color before stays kept."""
from helper import Client, begin, done, ok

begin()
from filament_tool import db, settings
from filament_tool.main import app

c = Client(app)
cabs = settings.load()["cabinets"]
cabs[0].update(lock=True, mats=[])
r = c.post("/api/layout", json={"cabinets": cabs[:1]})
ok("storage with the option", r.status_code == 200 and r.json()["ok"], r.text[:200])


def sql(q, *a):
    with db.session(write=True) as conn:
        return [tuple(x) for x in conn.execute(q, a)]


def scan(*tags, first=1):
    c.post("/api/batch/start")
    for n, v in enumerate(tags):
        c.post("/api/simulate", json={"uid": f"AABBCC0{n}", "tray_uid": f"{n + first:032X}", "variant_id": v, "color_rgba": "FF0000FF"})
    return c.post("/api/batch/finish", json={}).json()["items"]


LOCKS = "SELECT s.id FROM slot_locks k JOIN slots s USING (cabinet, row, pos) ORDER BY s.id"
known = [x[0] for x in sql("SELECT variant_id FROM products WHERE variant_id IS NOT NULL ORDER BY id LIMIT 3")]
got = scan(*known)
ok("three stored, three slots kept", [x["action"] for x in got] == ["new"] * 3 and len(sql(LOCKS)) == 3, (got, sql(LOCKS)))
c.post("/api/batch/discard")
ok("discarded: no slot is kept any more", sql(LOCKS) == [] and sql("SELECT id FROM spools") == [], sql(LOCKS))

one = scan(known[0])[0]["spool"]
c.post(f"/api/spools/{one['id']}/empty")
ok("used up: its slot stays kept", sql(LOCKS) == [(one["slot_id"],)], sql(LOCKS))
two = scan(known[0], first=9)[0]["spool"]
c.post("/api/batch/discard")
ok("kept before the scan: still kept", two["slot_id"] == one["slot_id"] and sql(LOCKS) == [(one["slot_id"],)], (two["slot_id"], sql(LOCKS)))
done()
