"""A spool taken off a scale may be the one that goes into an AMS slot next, but not when it hangs on another scale by now, and not when
the scale only finds out hours later (it was unplugged): the next slot that fills up holds another spool then."""
from helper import Client, Clock, begin, done, new_spool, ok, printer, report, spool, tray, unit
from filament_tool import main, scales, wireless_reader as wr
from filament_tool.api import machines

begin()
clock = scales.time = machines.time = wr.time = Clock()
c = Client(main.app)
UID, SLOT = "A1B2C3D4", "AMS 1 · Slot 2"
s = new_spool(tray_uid="NFC-" + UID, tag_uid=UID, remain_pct=90, opened_at="2026-01-01", weighed=1)


def pair(name):
    me = wr.pair(wr.new_code()["code"], name, "0.9.4-esphome", "PixxelScale neo (ESP32)")
    return {"Authorization": "Bearer " + me["token"]}


def hello(who, on, grams=0):
    b = {"kind": "scale", "fw": "0.9.4", "cell": "ok", "calibrated": True, "on": on, "grams": grams, "steady": True, **({"uid": UID} if on else {})}
    assert c.post("/api/wreader/hello", json=b, headers=who).status_code == 200


def hang(who):
    c.post("/api/wreader/scan", json={"uid": UID}, headers=who)
    clock.go(3)
    hello(who, True, 900)
    assert c.post("/api/wreader/weight", json={"uid": UID, "grams": 900}, headers=who).json().get("rest_g")


def off(who):
    hello(who, False)
    clock.go(16)
    hello(who, False)


one, two = pair("One"), pair("Two")
p = printer("p1")
EMPTY = [{"id": str(i)} for i in range(4)]
amss = lambda filled: report(p, gcode_state="IDLE", ams=unit(*[tray(i) if i in filled else EMPTY[i] for i in range(4)], bits=f"{sum(1 << i for i in filled):x}"))
amss([0])

hang(one)
off(one)
amss([0, 1])
ok("taken off and put into the AMS: assigned", spool(s)["ams_slot"] == SLOT, spool(s))
amss([0])

hang(one)
clock.go(5)
hang(two)           # at the second scale before the first one is sure that it is empty
off(one)
hello(two, True, 900)
amss([0, 1])
ok("hangs on the second scale: another spool went into the AMS", spool(s)["ams_slot"] is None, spool(s))
amss([0])
off(two)
clock.go(400)

for restart in (False, True):
    hang(one)
    clock.go(10)
    hello(one, True, 900)
    clock.go(5 * 3600)      # the scale has no power, or PixxelSpool is off; the spool is put away meanwhile
    if restart:
        scales._st.clear()
    off(one)
    amss([0, 1])
    ok(f"taken off hours ago: another spool went into the AMS (restarted: {restart})", spool(s)["ams_slot"] is None, spool(s))
    amss([0])
    clock.go(400)
    hang(one)
    clock.go(5 * 3600)
    if restart:
        scales._st.clear()
    hello(one, False)
    clock.go(2)
    amss([0, 1])
    ok(f"... also before the scale is sure (restarted: {restart})", spool(s)["ams_slot"] is None, spool(s))
    amss([0])
    clock.go(20)
    hello(one, False)
    clock.go(400)
done()
