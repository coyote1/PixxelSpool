"""A new spool in the AMS is asked about (its color, did it come with the order?) and changed at the printer before the answer: the answer is not
taken for the other spool."""
from helper import ROOT, Client, begin, done, ok

begin(update_check=False)
from filament_tool import db, main
from filament_tool.api import ams

web = Client(main.app)
A, B = "A" * 32, "B" * 32
lies = {"now": A}
ams.view = lambda *a, **k: [{"entity": "ams_1_1", "printer": "p1", "name": "AMS 1 · 1", "tray_uuid": lies["now"], "color": "#123456FF", "type": "PLA", "match": None, "spool": None}]
p1, p2 = [r["id"] for r in db.connect().execute("SELECT id FROM products ORDER BY id LIMIT 2")]
take = lambda pid, **k: web.post("/api/ams/adopt", json={"entity": "ams_1_1", "printer": "p1", "product_id": pid, **k})
have = lambda: [tuple(r) for r in db.connect().execute("SELECT product_id, tray_uid FROM spools ORDER BY id")]
lies["now"] = B
r = take(p1, tray_uuid=A)
ok("another spool lies there by now: refused, nothing is added", r.status_code >= 400 and "another spool" in r.text and have() == [], (r.text, have()))
r = take(p2, tray_uuid=B.lower())
ok("the one that was asked about: added with its color", r.status_code == 200 and have() == [(p2, B)], (r.text, have()))
lies["now"] = A
r = take(p1)
ok("a page from before the update does not name it: as before", r.status_code == 200 and have() == [(p2, B), (p1, A)], (r.text, have()))
js = (ROOT / "filament_tool" / "static" / "js" / "ams.js").read_text()
ok("the page names the spool it asked about", "tray_uuid: t.tray_uuid, product_id" in js)
done()
