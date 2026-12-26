""""Discard the scans" while another device has stored a list of its own since: only the list the page shows is discarded, never the
one of the other device."""
import re
from helper import ROOT, Client, begin, done, ok

begin()
from filament_tool import db
from filament_tool.main import app

c = Client(app)
known = [r["variant_id"] for r in db.connect().execute("SELECT variant_id FROM products WHERE variant_id IS NOT NULL ORDER BY id LIMIT 4")]


def scan(*nums):
    c.post("/api/batch/start")
    for n in nums:
        c.post("/api/simulate", json={"uid": f"AABBCC0{n}", "tray_uid": f"{n + 1:032X}", "variant_id": known[n], "color_rgba": "FF0000FF"})
    return c.post("/api/batch/finish", json={}).json()["items"]


tags = lambda items: [x["spool"]["tray_uid"] for x in items]
here = lambda: sorted(r["tray_uid"] for r in db.connect().execute("SELECT tray_uid FROM spools"))
mine, other = scan(0, 1), scan(2, 3)
r = c.post("/api/batch/discard", json={"tags": tags(mine)}).json()
ok("another list was stored since: it stays", r == {"ok": False} and here() == sorted(tags(mine) + tags(other)), (r, here()))
r = c.post("/api/batch/discard", json={"tags": tags(other)}).json()
ok("the one stored last, by its own page: discarded", r.get("ok") and r["deleted"] == 2 and here() == sorted(tags(mine)), (r, here()))
last = scan(2)
r = c.post("/api/batch/discard").json()
ok("a page from before the update sends no tags: as before", r.get("ok") and here() == sorted(tags(mine)), (r, here()))

js = (ROOT / "filament_tool" / "static" / "js" / "batch.js").read_text()
ok("the page says which list it means", re.search(r'api\("api/batch/discard", \{ method: "POST", body: \{ tags \} \}\)', js))
done()
