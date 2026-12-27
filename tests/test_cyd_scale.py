"""The scale with a display of this fork (scale.py, api/cydscale.py): its list, finding a spool, weighing. And what Home Assistant
gets for each spool, with the switch as it was before 1.5."""
import json

from helper import Client, begin, done, ok
from filament_tool import db, main, settings, wireless_reader as wr

begin()
settings.save({"setup_done": True})
c = Client(main.app)
me = wr.pair(wr.new_code()["code"], "Scale", "0.2.1-scale", "CYD")
H = {"Authorization": "Bearer " + me["token"]}
with db.session(write=True) as conn:
    conn.execute("DELETE FROM spools")
    pid = conn.execute("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = 'PLA Basic' LIMIT 1").fetchone()["id"]
    for i, uid, pct in ((1, "NFC-04A1B2C3D4E5F6", 48.3), (2, "BAMBU2", None), (3, "BAMBU3", 100)):
        conn.execute("INSERT INTO spools (id, product_id, tray_uid, status, remain_pct, created_at, updated_at) VALUES (?, ?, ?, 'stored', ?, datetime('now'), datetime('now'))",
                     (i, pid, uid, pct))
    conn.execute("INSERT INTO stickers (uid, url, spool_id) VALUES ('04FFFFFFFFFFFF', '', 3)")

ok("the list needs the token", c.get("/api/wreader/spools").status_code == 401)
r = c.get("/api/wreader/spools?per=2&page=1", headers=H).json()
ok("the list comes in pages", (r["total"], r["pages"], len(r["spools"])) == (3, 2, 2), r)
by = {s["id"]: s for s in c.get("/api/wreader/spools?per=12&material=PLA", headers=H).json()["spools"]}
ok("percent and grams are whole numbers, the display reads no others", all(type(s[k]) in (int, type(None)) for s in by.values() for k in ("pct", "rest_g")), by)
ok("tenths of a percent count for the grams", (by[1]["pct"], by[1]["rest_g"]) == (48, 483), by[1])
ok("never weighed, and full", (by[2]["pct"], by[3]["pct"]) == (None, 100), by)

look = lambda **b: c.post("/api/wreader/lookup", json=b, headers=H).json()["spool"]
ok("found by its number", look(id=2)["id"] == 2)
ok("found by its sticker", look(uid="04A1B2C3D4E5F6")["id"] == 1)
ok("found by the sticker beside its Bambu tag", look(uid="04FFFFFFFFFFFF")["id"] == 3)
ok("a sticker nobody knows", look(uid="04000000000001") is None)

tare = by[1]["tare_g"]
r = c.post("/api/wreader/weigh", json={"spool_id": 1, "gross_g": tare + 457}, headers=H)
ok("weighed", r.status_code == 200 and r.json()["rest_g"] == 457 and r.json()["spool"]["rest_g"] == 457 and r.json()["spool"]["pct"] == 46, r.text)
with db.session() as conn:
    ok("compared only with weights of this scale", [x["src"] for x in conn.execute("SELECT src FROM weighings WHERE spool_id = 1")] == [me["id"]])
r = c.post("/api/wreader/weigh", json={"spool_id": 1, "gross_g": 5}, headers=H)
ok("less than the empty spool", r.status_code == 409 and r.json().get("error"), r.text)

# ------------------------------------------------------------ Home Assistant
st = c.get("/api/ha/state").json()
sp = next(x for x in st["storage"] if x["id"] == 1)
ok("a sensor for each spool gets everything", sp["full_g"] == 1000 and sp["tag"] is True and sp["measured_g"] == tare + 457 and sp["status"] == "stored"
   and sp["material"] == "PLA" and sp["brand"] == "Bambu Lab" and sp["measured_at"] and sp["opened_at"], sp)
ok("grams also for a spool of a line without a weight", sp["remain_g"] == 457, sp)


def before(**kept):
    settings.PATH.write_text(json.dumps({"setup_done": True, **kept}))
    return settings.load()["ha_extra"]


ok("on as before 1.5", before(ha_off=["external_spools"]) == ["each_spool"])
ok("switched off before 1.5 stays off", before(ha_off=["spool_entities"]) == [])
ok("switched off now stays off", before(ha_off=[], ha_extra=[]) == [])
settings.PATH.write_text(json.dumps({"setup_done": True, "ha_off": ["spool_entities"]}))
settings.save({"ha_off": []})
ok("still off once the old switch is gone from the file", settings.load()["ha_extra"] == [])
done()
