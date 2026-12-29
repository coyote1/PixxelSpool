"""Stock check that weighs as well (api/audit.py) with the scale with a display (scale.py): which spool shows there when, and that
a weight never lands at the wrong one."""
from helper import Client, begin, done, ok
from filament_tool import db, main, settings, wireless_reader as wr
from filament_tool.api import audit

begin()
settings.save({"setup_done": True})
c = Client(main.app)
me = wr.pair(wr.new_code()["code"], "Scale", "0.3.0-scale", "CYD")
H = {"Authorization": "Bearer " + me["token"]}
with db.session(write=True) as conn:
    conn.execute("DELETE FROM spools")
    slots = [r["id"] for r in conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY cabinet, row, pos LIMIT 5")]
    pids = [r["id"] for r in conn.execute("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = 'PLA Basic' LIMIT 6")]
    # 1 opened, 2 never opened, 3 with a sticker, 4 and 5 on one slot, 6 opened
    for i, slot, uid, pct, opened in ((1, 0, None, 60, "2026-01-01"), (2, 1, None, 100, None), (3, 2, "NFC-04A1B2C3D4E5F6", 50, "2026-01-01"),
                                      (4, 3, None, 40, "2026-01-01"), (5, 3, None, 30, "2026-01-01"), (6, 4, None, 80, "2026-01-01")):
        conn.execute("INSERT INTO spools (id, product_id, slot_id, tray_uid, status, remain_pct, opened_at, created_at, updated_at) "
                     "VALUES (?, ?, ?, ?, 'stored', ?, ?, datetime('now'), datetime('now'))", (i, pids[i - 1], slots[slot], uid, pct, opened))

hello = lambda g=0: c.post("/api/wreader/hello", json={"fw": "0.3.0-scale", "hw": "CYD", "nfc": True, "w": {"g": g, "steady": True}}, headers=H).json()
shows = lambda g=0: ((hello(g).get("pick") or {}).get("spool") or {}).get("id")
watch = lambda: c.get(f"/api/wreader/{me['id']}/pick")
post = lambda p, **b: c.post("/api/audit/" + p, json=b)
goto = lambda i: post("goto", idx=i).json()
tare = c.post("/api/wreader/lookup", json={"id": 1}, headers=H).json()["spool"]["tare_g"]
save = lambda sid, net: c.post("/api/wreader/weigh", json={"spool_id": sid, "gross_g": tare + net}, headers=H)
pct = lambda sid: c.get(f"/api/spools/{sid}").json()["remain_pct"]

hello()
watch()
ok("without the switch nothing changes", post("start").json()["weigh"] is False and shows() is None)
ok("then no weight is noted", save(6, 790).status_code == 200 and c.get("/api/audit").json()["weights"] == {})
ok("and none can be asked for", post("weigh", spool_id=1).status_code == 409)
post("stop")

st = post("start", weigh=True).json()
ok("with it", st["weigh"] is True and st["order"][0] == slots[0], st)
ok("the spool of the slot shows on the scale", shows() == 1)
n = hello()["pick"]["n"]
ok("the same choice until it is weighed", hello()["pick"]["n"] == n)
save(1, 590)
st = c.get("/api/audit").json()
ok("weighed counts as here", st["seen"]["1"]["kind"] == "ok" and st["last"]["kind"] == "weighed", st)
ok("before and after", st["weights"] == {"1": {"before_g": 600, "rest_g": 590, "odd": False}}, st["weights"])
goto(1)
ok("a spool nobody opened is not weighed", shows(tare + 590) is None and shows() is None)

goto(2)
ok("not while a spool lies there", shows(800) is None)
ok("once it is empty", shows() == 3)
c.post("/api/wreader/lookup", json={"uid": "04A1B2C3D4E5F6"}, headers=H)
audit.scan({"tray_uid": "NFC-04A1B2C3D4E5F6", "plain": True})
goto(4)
ok("walked on too early: the next one waits for the weight of the one that lies there", shows(tare + 480) == 3)
save(3, 480)
ok("then it may show, the display waits until the scale is empty", shows(tare + 480) == 6)
ok("the weight of the tag's spool", c.get("/api/audit").json()["weights"]["3"]["rest_g"] == 480)
c.post("/api/wreader/lookup", json={"uid": "04A1B2C3D4E5F6"}, headers=H)

goto(3)
ok("two on one slot: none by itself", shows() is None)
ok("the one picked", post("weigh", spool_id=5).status_code == 200 and shows() == 5)
ok("only one of this slot", post("weigh", spool_id=6).status_code == 409)
ok("too light is refused", c.post("/api/wreader/weigh", json={"spool_id": 5, "gross_g": 70}, headers=H).status_code == 409)
n = hello(70).get("pick")
ok("and it is sent again once the scale is empty", n is None and shows() == 5, n)
save(5, 700)
st = c.get("/api/audit").json()
ok("much heavier than in the books stands out", st["weights"]["5"]["odd"] is True, st["weights"])
ok("then the other one is left", shows(tare + 700) == 4)
save(5, 690)
ok("weighed again: before is still before the check", c.get("/api/audit").json()["weights"]["5"]["before_g"] == 300)
audit.load()
ok("undone, also after a restart", post("unweigh", spool_id=5).status_code == 200 and pct(5) == 30 and "5" not in c.get("/api/audit").json()["weights"])
with db.session() as conn:
    ok("its history too", conn.execute("SELECT COUNT(*) FROM events WHERE spool_id = 5 AND action = 'weighed'").fetchone()[0] == 0
       and conn.execute("SELECT measured_at FROM spools WHERE id = 5").fetchone()[0] is None)
ok("only once", post("unweigh", spool_id=5).status_code == 409)
post("confirm", spool_id=4, found_at=slots[3])
post("confirm", spool_id=5, found_at=slots[3])
ok("confirmed by hand: not weighed", shows() is None)

save(1, 580)
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET remain_pct = 20 WHERE id = 1")
ok("changed since (a print): not undone", post("unweigh", spool_id=1).status_code == 409 and pct(1) == 20)

goto(4)
shows()
c.post(f"/api/wreader/{me['id']}/pick", json={"spool": 2})
ok("“Weigh” at a spool comes first", shows() == 2)
c.post(f"/api/wreader/{me['id']}/pick", json={"spool": None})
post("stop")
ok("over: nothing waits on the display", shows() is None and c.get("/api/audit").json()["weights"] == {})
done()
