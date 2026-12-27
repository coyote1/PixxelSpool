"""Scale: weighing is not loading, put back by itself, into the AMS, used up. The time is made up."""
from types import SimpleNamespace
from helper import Client, Clock, begin, done
from filament_tool import amsmatch, clock_ng, clocks, db, main, scales, wireless_reader as wr
from filament_tool.api import ams, control, machines, readers

begin()
clock = Clock()
scales.time = machines.time = clock
clock_ng.call = lambda *a, **k: {}
sent = []
msgs = []
c = Client(main.app)
for r in list(wr.entries()):
    wr.remove(r["id"])
me = wr.pair(wr.new_code()["code"], "Scale", "0.9.3-esphome", "PixxelScale neo (ESP32)")
H = {"Authorization": "Bearer " + me["token"]}
clk = wr.add_display("Clock", host="192.0.2.99", via="ng", clock={})
U = {1: "A1B2C3D4", 2: "A1B2C3D5", 3: "A1B2C3D6"}
with db.session(write=True) as conn:
    conn.execute("DELETE FROM spools")
    pid = conn.execute("SELECT id FROM products LIMIT 1").fetchone()["id"]
    slots = [x[0] for x in conn.execute("SELECT id FROM slots WHERE id LIKE 'S-%' LIMIT 3")]
    for i, u in U.items():
        conn.execute("INSERT INTO spools (id,product_id,tray_uid,tag_uid,status,slot_id,in_cabinet,remain_pct,opened_at,weighed,created_at,updated_at) VALUES (?,?,?,?,'stored',?,1,90,'2026-01-01',1,'2026-01-01','2026-01-01')",
                     (i, pid, "NFC-" + u, u, slots[i - 1]))
holder = SimpleNamespace(state={"job": {"state": "idle"}, "trays": [{"name": "External spool", "loaded": False}]}, cfg={},
                         snapshot=lambda: {})
readers.printers["p9"] = holder
machines.direct = lambda p: True
scales.on_assigned = lambda t: sent.append(t)
scales.broadcast = lambda m: msgs.append(m)
entry = lambda: wr.entry(me["id"])
wr.keep(entry(), at={"printer": "p9", "slot": "External spool"})


def spool(i):
    with db.session() as conn:
        return dict(conn.execute("SELECT status,ams_slot,needs_return,slot_id,remain_pct FROM spools WHERE id=?", (i,)).fetchone())


def actions(i):
    with db.session() as conn:
        return [x[0] for x in conn.execute("SELECT action FROM events WHERE spool_id=? ORDER BY id", (i,))]


def hello(on, g=0, steady=True, uid=None):
    b = {"kind": "scale", "fw": "0.9.3", "hw": "PixxelScale neo", "nfc": True, "cell": "ok", "calibrated": True, "on": on,
         "grams": g, "steady": steady}
    if uid:
        b["uid"] = uid
    r = c.post("/api/wreader/hello", json=b, headers=H)
    assert r.status_code == 200
    return r.json()


def hang(i, g):
    assert c.post("/api/wreader/scan", json={"uid": U[i]}, headers=H).json()["kind"] == "known"
    clock.go(3)
    hello(True, g - 100, False, U[i])
    clock.go(3)
    hello(True, g, True, U[i])
    return c.post("/api/wreader/weight", json={"uid": U[i], "grams": g}, headers=H).json()


def off(secs=20):
    hello(False)
    clock.go(secs)
    hello(False)


def reset():
    clock.go(4000)
    hello(False)
    clock.go(20)
    hello(False)
    clock.go(4000)
    hello(False)
    sent.clear()
    msgs.clear()
    scales._last.clear()
    clocks._st.clear()
    with db.session(write=True) as conn:
        conn.execute("UPDATE spools SET status='stored',ams_slot=NULL,printer_id=NULL,ams_bound=0,needs_return=0,remain_pct=90,weighed=1")
        conn.execute("DELETE FROM events")
    holder.state["trays"][0]["loaded"] = False
    holder.state["job"]["state"] = "idle"


kinds = lambda: [(m["type"], m.get("state")) for m in msgs if m["type"] != "changed"]
net = scales.brands.net_g
tare = 250
with db.session() as conn:
    q = scales.logic.get_spool(conn, 1)
    net = scales.brands.net_g(q)
    tare = scales.brands.tare_g(q)
G = lambda p: tare + net * p // 100

# 1 weighed only
reset()
r = hang(1, G(80))
assert r["rest_g"] == net * 80 // 100 and spool(1)["status"] == "stored" and entry()["on"].get("seat")
clock.go(4)
off()
assert spool(1)["status"] == "stored" and not spool(1)["needs_return"] and not sent and "to_ams" not in actions(1), actions(1)

# four in a row
for i in (1, 2, 3):
    hang(i, G(70))
    clock.go(2)
    off(5)
clock.go(30)
hello(False)
assert not sent and all(spool(i)["status"] == "stored" for i in (1, 2, 3))

# swapped without the empty scale being noticed
hang(1, G(70))
hang(2, G(60))
assert entry()["on"]["spool"] == 2 and not sent
clock.go(20)
hello(True, G(60), True, U[2])
assert spool(2)["ams_slot"] == "External spool" and len(sent) == 1
hang(1, G(65))
assert spool(2)["ams_slot"] is None and spool(2)["needs_return"] == 1 and spool(1)["ams_slot"] is None
clock.go(20)
hello(True, G(65), True, U[1])
assert spool(1)["ams_slot"] and len(sent) == 2

# taken off: put back after 5 min; undo
msgs.clear()
clock.go(300)
hello(True, G(65), True, U[1])
assert spool(2)["status"] == "stored" and not spool(2)["needs_return"] and ("autoback", None) in kinds()
r = c.post("/api/spools/2/return/undo")
assert r.status_code == 200 and spool(2)["needs_return"] == 1 and "put_back" not in actions(2), (r.text, actions(2))
assert c.post("/api/spools/2/return/undo").status_code != 200
off()
assert spool(1)["needs_return"] == 1
clock.go(200)
hello(False)
assert spool(1)["needs_return"] == 1
r = hang(1, G(65))
clock.go(2)
off()
clock.go(200)
hello(False)
assert spool(1)["needs_return"] == 1
clock.go(120)
hello(False)
assert not spool(1)["needs_return"]

# loaded before the 15 s are over
reset()
hang(3, G(80))
assert spool(3)["ams_slot"] is None
holder.state["trays"][0]["loaded"] = True
clock.go(1)
hello(True, G(80) + 15, False, U[3])
assert spool(3)["ams_slot"]
assert entry()["on"].get("seat") is None
holder.state["trays"][0]["loaded"] = False
hello(True, G(80), True, U[3])
clock.go(70)
hello(True, G(80) - 30, True, U[3])
assert spool(3)["remain_pct"] < 80

# setting: at once / never back
reset()
assert c.patch(f"/api/wreader/{me['id']}", json={"seat_s": 0, "back_min": 0}).status_code == 200
assert c.patch(f"/api/wreader/{me['id']}", json={"seat_s": 7}).status_code == 400
hang(1, G(80))
assert spool(1)["ams_slot"]
off()
clock.go(5000)
hello(False)
assert spool(1)["needs_return"] == 1
c.patch(f"/api/wreader/{me['id']}", json={"seat_s": 15, "back_min": 5})

# into the AMS
reset()
tray = {"entity": "bambu:2", "name": "AMS 1 · Slot 3", "printer": "p9", "assignable": True, "state": "PLA", "type": "PLA",
        "occupied": True}
view = [[]]
ams.view = lambda p=None: view[0]
amsmatch.no_tag_tray = lambda t: True
machines.broadcast = lambda m: msgs.append(m)
control.send_slot = lambda t: sent.append(t)
machines._untagged_seen.clear()
machines._auto_assign("p9")
hang(1, G(80))
view[0] = [tray]
machines._auto_assign("p9")
assert spool(1)["ams_slot"] is None
for wait in (3, 60, 299):
    reset()
    view[0] = []
    machines._auto_assign("p9")
    hang(1, G(80))
    clock.go(1)
    hello(False)
    clock.go(wait)
    if wait > 10:
        hello(False)
    view[0] = [tray]
    machines._auto_assign("p9")
    assert spool(1)["ams_slot"] == "AMS 1 · Slot 3", (wait, spool(1))
    clock.go(400)
    hello(False)
    assert spool(1)["ams_slot"] and spool(1)["status"] == "in_use"
reset()
view[0] = []
machines._auto_assign("p9")
hang(1, G(80))
clock.go(20)
hello(True, G(80), True, U[1])
assert spool(1)["ams_slot"] == "External spool"
hello(False)
clock.go(5)
view[0] = [tray]
machines._auto_assign("p9")
assert spool(1)["ams_slot"] == "AMS 1 · Slot 3"
reset()
view[0] = []
machines._auto_assign("p9")
hang(1, G(80))
off()
clock.go(301)
view[0] = [tray]
machines._auto_assign("p9")
assert spool(1)["ams_slot"] is None

# used up
for g in (tare + 8, tare, tare - 12):
    reset()
    r = hang(2, g)
    k = kinds()
    v = clocks.answer(wr.entry(clk["id"]))["show"]
    assert ("weighed", "used") in k and spool(2)["remain_pct"] == 0 and v["k"] == "empty"
    n = len(msgs)
    clock.go(20)
    hello(True, g, True, U[2])
    clock.go(70)
    hello(True, g, True, U[2])
    assert ("weighed", "used") not in [(m["type"], m.get("state")) for m in msgs[n:]]
    off()
    clock.go(400)
    hello(False)
    assert spool(2)["needs_return"] == 1 and spool(2)["status"] == "in_use"  # not put back by itself: it is asked about
reset()
hang(2, tare + 5)
assert c.post(f"/api/wreader/{me['id']}/weight/undo?spool=2").status_code == 200
assert spool(2)["remain_pct"] == 90
reset()
assert hang(2, tare - 30)["weigh"] == "too light"
reset()
hang(2, tare + 25)
assert ("weighed", "taken") in kinds() and spool(2)["remain_pct"] > 0

# on its own
wr.keep(entry(), at=None)
reset()
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET status='in_use',needs_return=1 WHERE id=3")
hang(3, G(50))
clock.go(60)
hello(True, G(50), True, U[3])
assert spool(3)["ams_slot"] is None and spool(3)["needs_return"] == 1
off()
clock.go(301)
hello(False)
assert spool(3)["status"] == "stored"

# restarted meanwhile: the scale's entry remembers
wr.keep(entry(), at={"printer": "p9", "slot": "External spool"})
reset()
hang(1, G(80))
scales._st.clear()
clock.go(20)
hello(True, G(80), True, U[1])
assert spool(1)["ams_slot"] == "External spool"
off()
scales._st.clear()
clock.go(301)
hello(False)
assert spool(1)["status"] == "stored"
readers.printers.pop("p9")

done()
