"""The scale with a display of this fork (scale.py, api/cydscale.py): its list, finding a spool, weighing. And what Home Assistant
gets for each spool, with the switch as it was before 1.5."""
import json

from helper import Client, begin, done, ok
from filament_tool import db, main, scales, settings, wireless_reader as wr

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
    ok("compared only with weights of this scale", [x["src"] for x in conn.execute("SELECT src FROM weighings WHERE spool_id = 1")] == [me["id"] + ":0"])
r = c.post("/api/wreader/weigh", json={"spool_id": 1, "gross_g": 5}, headers=H)
ok("less than the empty spool", r.status_code == 409 and r.json().get("error"), r.text)

ok("why, for the display", r.json()["weigh"] == "too light")
ok("far too heavy", c.post("/api/wreader/weigh", json={"spool_id": 1, "gross_g": 2900}, headers=H).json().get("weigh") == "too heavy")
ok("no such spool", c.post("/api/wreader/weigh", json={"spool_id": 99, "gross_g": 900}, headers=H).status_code == 409)
ok("no number", c.post("/api/wreader/weigh", json={"spool_id": 1, "gross_g": "x"}, headers=H).status_code == 409)

# ------------------------------------------------------------ chosen in PixxelSpool
hello = lambda **w: c.post("/api/wreader/hello", json={"fw": "0.3.0-scale", "hw": "CYD", "nfc": True, "w": w}, headers=H).json()
page = lambda m="get", **b: getattr(c, m)(f"/api/wreader/{me['id']}/pick", **({"json": b} if m == "post" else {}))
ok("not in the list before it said its weight", c.get("/api/wreader/cyd").json() == {"scales": []})
ok("nor without a calibration", "pick" not in hello(g=None, steady=False) and c.get("/api/wreader/cyd").json() == {"scales": []})
r = hello(g=0, steady=True)
ok("in the list", [x["id"] for x in c.get("/api/wreader/cyd").json()["scales"]] == [me["id"]] and "pick" not in r and "fast" not in r, r)
ok("it is no PixxelScale", wr.entry(me["id"]).get("kind") in (None, "reader") and not wr.summary()["scales"])
ok("only a spool that is there", page("post", spool=99).status_code == 404 and page("post", spool="1").status_code == 404)
r = page("post", spool=3).json()
ok("its weight for the window", r == {"ready": True, "grams": 0, "steady": True}, r)
a, b = hello(g=0, steady=True), hello(g=0, steady=True)
ok("the display gets the spool until it is weighed", a["pick"] == b["pick"] and a["pick"]["spool"]["id"] == 3 and a["fast"] > 0, a)
hello(g=812, steady=False)
ok("live", page().json() == {"ready": True, "grams": 812, "steady": False})
page("post", spool=None)
r = hello(g=0, steady=True)["pick"]
ok("closed without a weight", r["spool"] is None and r["n"] > a["pick"]["n"], r)
page("post", spool=3)
n = hello(g=0, steady=True)["pick"]["n"]
said = []
scales.broadcast = said.append
r = c.post("/api/wreader/weigh", json={"spool_id": 3, "gross_g": tare + 612}, headers=H).json()
ok("saved to the gram", r["rest_g"] == 612 and r["spool"]["rest_g"] == 612, r)
ok("the pages hear it", [(m["state"], m["spool"]["id"], m["rest_g"], m["undo"]) for m in said if m["type"] == "weighed"] == [("taken", 3, 612, True)], said)
ok("then it no longer waits", "pick" not in hello(g=0, steady=True) and n > r["rest_g"])
ok("undone", c.post(f"/api/wreader/{me['id']}/weight/undo?spool=3").status_code == 200 and look(id=3)["pct"] == 100, look(id=3))
ok("a scale somebody else is", c.get("/api/wreader/nope/pick").status_code == 404)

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
