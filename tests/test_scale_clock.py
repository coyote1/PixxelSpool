"""Scale and pixel clock: what the clock shows from the first beep to the second and after."""
import time
from types import SimpleNamespace
from helper import Client, begin, done
from filament_tool import clock_ng, clocks, db, main, scales, wireless_reader as wr
from filament_tool.api import machines, readers

now = [1000.0]
begin()
clocks.time = SimpleNamespace(monotonic=lambda: now[0], time=time.time, localtime=time.localtime, sleep=time.sleep)
clock_ng.call = lambda *a, **k: {}
c = Client(main.app)
for r in list(wr.entries()):
    wr.remove(r["id"])
code = wr.new_code()["code"]
me = wr.pair(code, "Scale", "0.9.3-esphome", "PixxelScale neo (ESP32)")
H = {"Authorization": "Bearer " + me["token"]}
clk = wr.add_display("Clock", host="192.0.2.99", via="ng", clock={})
with db.session(write=True) as conn:
    conn.execute("DELETE FROM spools")
    pid = conn.execute("SELECT id FROM products LIMIT 1").fetchone()["id"]
    slots = [x[0] for x in conn.execute("SELECT id FROM slots LIMIT 3")]

    for i, u in ((1, "A1B2C3D4"), (2, "A1B2C3D5")):
        conn.execute("INSERT INTO spools (id,product_id,tray_uid,tag_uid,status,slot_id,in_cabinet,remain_pct,created_at,updated_at) VALUES (?,?,?,?,'in_use',?,1,50,'2026-01-01','2026-01-01')",
                     (i, pid, "NFC-" + u, u, slots[i - 1]))
entry = lambda: wr.entry(me["id"])


def hello(on, g, steady=True, uid=None):
    b = {"kind": "scale", "fw": "0.9.3", "hw": "PixxelScale neo", "nfc": True, "cell": "ok", "calibrated": True, "on": on,
         "grams": g, "steady": steady}
    if uid:
        b["uid"] = uid
    return c.post("/api/wreader/hello", json=b, headers=H).json()


def show():
    clocks._drop(clk["id"], lambda m: m["until"] is not None and m["until"] <= now[0])
    a = clocks.answer(wr.entry(clk["id"]))["show"]
    return a and {k: a.get(k) for k in ("k", "t", "g", "s", "st") if a.get(k) is not None}


def run(uid, g, title, slot):
    clocks._st.clear()
    clocks._scale.clear()
    scales._st.clear()
    scales._last.clear()
    hello(False, 0)
    assert show() is None
    clocks.wake.clear()
    c.post("/api/wreader/scan", json={"uid": uid}, headers=H).json()
    s = show()
    assert s == {"k": "weighing", "t": slot}
    now[0] += 3
    hello(True, g - 200, False, uid)
    assert show()["k"] == "weighing"
    now[0] += 2
    hello(True, g, True, uid)
    assert show()["k"] == "weighing"
    c.post("/api/wreader/weight", json={"uid": uid, "grams": g}, headers=H)
    s = show()
    assert s["k"] == "weight" and s["s"] == slot and s["st"]
    now[0] += 5
    hello(True, g, True, uid)
    assert show()["k"] == "weight"
    now[0] += 6
    hello(True, g, True, uid)
    assert show() is None
    now[0] += 60
    hello(False, 0)


run("A1B2C3D4", 900, "scale on its own", slots[0])
assert show() == {"k": "spool", "t": slots[0]}
printers = {"p9": SimpleNamespace(state={"job": {"state": "idle"}, "trays": [{"name": "External spool", "loaded": False}]}, cfg={},
                                  snapshot=lambda: {})}
readers.printers["p9"] = printers["p9"]
machines.direct = lambda p: True
scales.on_assigned = lambda t: None
wr.keep(entry(), at={"printer": "p9", "slot": "External spool"})
run("A1B2C3D5", 800, "scale at the printer", slots[1])

# the same spool hung up again, the holder is now its place: still its own slot
run("A1B2C3D5", 790, "at the printer, again", slots[1])

# filament loaded: no second beep, the clock does not get stuck
clocks._st.clear()
clocks._scale.clear()
printers["p9"].state["trays"][0]["loaded"] = True
c.post("/api/wreader/scan", json={"uid": "A1B2C3D4"}, headers=H)
c.post("/api/wreader/weight", json={"uid": "A1B2C3D4", "grams": 870}, headers=H).json()
assert show()["k"] == "weight"

# while it prints a tag that is read again says nothing
clocks._st.clear()
clocks._scale.clear()
printers["p9"].state["job"]["state"] = "running"
c.post("/api/wreader/scan", json={"uid": "A1B2C3D4"}, headers=H)
assert show() is None
printers["p9"].state["job"]["state"] = "idle"
printers["p9"].state["trays"][0]["loaded"] = False

# only held to it, never hung up: gone after 20 s
clocks._st.clear()
clocks._scale.clear()
c.post("/api/wreader/scan", json={"uid": "A1B2C3D4"}, headers=H)
now[0] += 19
assert show()["k"] == "weighing"
now[0] += 2
assert show() is None

# hung up and taken off again before its weight is there
clocks._st.clear()
clocks._scale.clear()
c.post("/api/wreader/scan", json={"uid": "A1B2C3D4"}, headers=H)
hello(True, 870, False)
hello(False, 0)
assert (show() or {}).get("k") != "weighing"

# another spool while the first is weighed: the last one counts
clocks._st.clear()
clocks._scale.clear()
for u in ("A1B2C3D4", "A1B2C3D5"):
    c.post("/api/wreader/scan", json={"uid": u}, headers=H)
assert show()["t"] == slots[1] and len(clocks._st[clk["id"]]["msgs"]) == 1

# settings of the clock: slots off, weight off
e = wr.entry(clk["id"])
for cfg, want in (({"scan": 0}, "weight"), ({"weight": 0}, None)):
    wr.keep(e, clock=cfg)
    clocks._st.clear()
    clocks._scale.clear()
    c.post("/api/wreader/scan", json={"uid": "A1B2C3D4"}, headers=H)
    first = show()
    hello(True, 870, True, "A1B2C3D4")
    c.post("/api/wreader/weight", json={"uid": "A1B2C3D4", "grams": 870}, headers=H)
    if "scan" in cfg:
        assert first is None and show()["k"] == "weight" and "s" not in show()
    else:
        assert first["k"] == "spool" and show()["k"] == "spool"
wr.keep(e, clock={"sound": True})
wr.seen(e)
clocks.test(clk["id"], "weight")
assert "weight" in [m["view"]["k"] for m in clocks._st[clk["id"]]["msgs"]]

# an unknown spool as before: what it is for 5 s, then its weight
clocks._st.clear()
clocks._scale.clear()
wr.keep(entry(), at=None)
a = c.post("/api/wreader/scan", json={"uid": "0102030A"}, headers=H).json()
hello(True, 500, True)
now[0] += 6
assert show()["k"] == "weight"
readers.printers.pop("p9")

done()
