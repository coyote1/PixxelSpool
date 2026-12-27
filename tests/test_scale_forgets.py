"""Spools were deleted while one hangs on the scale: a new spool with the same number does not get its weight."""
from helper import Client, Clock, begin, done, new_spool, ok, spool
from filament_tool import db, main, scales, scanning, wireless_reader as wr
from filament_tool.api import backups

begin()
clock = scales.time = Clock()
c = Client(main.app)
me = wr.pair(wr.new_code()["code"], "Scale", "0.9.3-esphome", "PixxelScale neo (ESP32)")
H = {"Authorization": "Bearer " + me["token"]}
UID = "A1B2C3D4"
entry = lambda: wr.entry(me["id"])


def hello(on=True, uid=UID):
    c.post("/api/wreader/hello", json={"kind": "scale", "fw": "0.9.3", "hw": "PixxelScale neo", "nfc": True, "cell": "ok", "calibrated": True,
                                       "on": on, "grams": 700 if on else 0, "steady": True, "uid": uid if on else ""}, headers=H)


def hang():
    """The only spool (number 1) hangs on the scale: 450 g left."""
    with db.session(write=True) as conn:
        for t in ("events", "usage", "weighings", "yields", "spools"):
            conn.execute(f"DELETE FROM {t}")
    scales._st.clear()
    scales._last.clear()
    wr.keep(entry(), on=None, back=None)
    s = new_spool(tray_uid="NFC-" + UID, tag_uid=UID, remain_pct=90, opened_at="2026-01-01", weighed=1)
    c.post("/api/wreader/scan", json={"uid": UID}, headers=H)
    clock.go(3)
    hello()
    c.post("/api/wreader/weight", json={"uid": UID, "grams": 700}, headers=H)
    assert s == 1 and spool(s)["remain_pct"] == 45 and entry()["on"]["spool"] == s, (s, entry())


for name, gone in (("storage reset", lambda: c.post("/api/reset", json={"confirm": scanning.RESET_WORD})),
                   ("spool deleted", lambda: c.delete("/api/spools/1")),
                   ("several deleted", lambda: c.post("/api/spools/bulk", json={"ids": [1], "action": "delete"}))):
    hang()
    r = gone()
    ok(name, r.status_code == 200, r.text)
    clock.go(86400)         # the scale was off meanwhile
    full = new_spool(remain_pct=100)
    same = new_spool(tray_uid="NFC-" + UID, tag_uid=UID, remain_pct=50)     # the one that hangs there, entered again
    hello()
    clock.go(70)
    hello()
    ok(name + ": the new spool stays full", full == 1 and spool(full)["remain_pct"] == 100, spool(full))
    ok(name + ": the one on the scale is found again", spool(same)["remain_pct"] == 45 and entry()["on"]["spool"] == same, (spool(same), entry()))

hang()
clock.go(5)
hello(False)
clock.go(20)
hello(False)
assert [b["spool"] for b in entry()["back"]] == [1], entry()
c.delete("/api/spools/1")
ok("nothing left to put back", not entry().get("back"), entry())

hang()
other = new_spool(remain_pct=30)
c.delete(f"/api/spools/{other}")
ok("another spool deleted: the scale keeps its own", (entry().get("on") or {}).get("spool") == 1, entry())
copy = db.backup("before-test")
ok("backup restored", backups._restore({"inventory.db": copy.read_bytes()})["ok"])
ok("another stock: looked for again", not entry().get("on"), entry())
hello()
ok("... and found by its tag", entry()["on"]["spool"] == 1, entry())
done()
