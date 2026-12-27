"""The PixxelScale over a longer time: empty spools of a line, prints at the same printer, days switched off, a new calibration."""
import time, types
from helper import Clock, begin, done, ok
from filament_tool import actions, brands, clock_ng, db, logic, scales, wireless_reader as wr
from filament_tool.api import machines, readers

begin()

clock = Clock()

scales.time = clock

sent = []

events = []
scales.on_assigned = lambda t: sent.append(("assign", t))
scales.on_cleared = lambda t: sent.append(("clear", t))
scales.broadcast = lambda m: events.append(m)


def sql(q, *a):
    with db.session(write=True) as c:
        r = c.execute(q, a)
        return r.lastrowid if q.startswith("INSERT") else r.fetchone()


def pair(name):
    i = wr.pair(wr.new_code()["code"], name, "0.9.4-esphome", "neo")["id"]
    wr.keep(wr.entry(i), kind="scale")
    return i


A, B = pair("A"), pair("B")
entry = wr.entry
about = lambda x: scales.about(entry(x))
bambu_pla = sql("SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.brand IS NULL LIMIT 1")[0]
LINE = sql("INSERT INTO lines (name,brand,spool_g,net_g) VALUES ('PLA X','Foo',200,1000)")
foreign = sql("INSERT INTO products (line_id,color_name,hex) VALUES (?,'Red','#ff0000')", LINE)


def new_spool(product, **k):
    i = sql("INSERT INTO spools (product_id,remain_pct,status) VALUES (?,100,'in_use')", product)
    for name, v in k.items():
        sql(f"UPDATE spools SET {name}=? WHERE id=?", v, i)
    return i


def spool(i):
    with db.session() as c:
        return logic.get_spool(c, i)


def mark_empty(i):
    with db.session(write=True) as c:
        actions.mark_empty(c, i)


def tare():
    return sql("SELECT spool_g FROM lines WHERE id=?", LINE)[0]


def set_tare(g):
    sql("UPDATE lines SET spool_g=? WHERE id=?", g, LINE)


# weighed with 40 g on it, then printed empty: that weight says nothing about the empty spool
for _ in range(3):
    s = new_spool(foreign, remain_pct=5)
    r = scales.weigh(entry(A), s, 240, show=True)
    ok("40 g left", r["rest_g"] == 40 and r["pct"] == 4, r)
    clock.go(3600)
    sql("UPDATE spools SET ran_out=?,remain_pct=0 WHERE id=?", time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(clock.time())), s)
    mark_empty(s)
ok("printed empty after weighing: not counted", about(A)["check"]["state"] == "few" and about(A)["check"]["n"] == 0
   and tare() == 200, about(A)["check"])

# two scales say the same: this line's empty spool weighs 186 g
for _ in range(3):
    s = new_spool(foreign, remain_pct=5)
    for x in (A, B):
        scales.weigh(entry(x), s, 186, show=True)
    mark_empty(s)
for x in (A, B):
    ok("the empty spool is lighter", (about(x)["check"]["state"], about(x)["check"]["off"], about(x)["check"]["tare"]) == ("line",
            -14, 200), about(x)["check"])
scales.check(A, "tare")
ok("taken over, and right for the other scale too", tare() == 186 and about(B)["check"]["state"] == "ok",
   (tare(), about(B)["check"]))

# a print runs from the AMS of this printer, the spool is only weighed at its holder
SLOT = "External spool"
UID = "04A1B2C3D4E5F6"
printer = types.SimpleNamespace(state={"job": {"state": "running"}, "trays": [{"name": SLOT, "loaded": False}]}, cfg={},
                                snapshot=lambda: {})
readers.printers["p9"] = printer
machines.direct = lambda p: True
at = {"printer": "p9", "slot": SLOT}
wr.keep(entry(A), at=at, empties=None)
s = new_spool(bambu_pla, remain_pct=50, tray_uid="NFC-" + UID, tag_uid=UID)
full = brands.tare_g(spool(s)) + 500


def scan(g, uid=UID):
    scales.scanned(A)
    return scales.arrived(entry(A), uid, {"tray_uid": "NFC-" + uid}, g)


def hello(g=0, uid=UID):
    return scales.heard(entry(A), {"on": bool(g), "grams": g, "steady": True, "calibrated": True, "cell": "ok",
                                   **({"uid": uid} if g else {})})


def taken_off(wait=4):
    hello()
    clock.go(wait)
    hello()


ok("the AMS prints, not the holder", not scales.loaded(at) and scales.printing("p9"))
r = scan(full)
ok("weighed", r["rest_g"] == 500 and r["pct"] == 50, r)
ok("not assigned while it prints", spool(s)["ams_slot"] is None and not sent, sent)
taken_off()
ok("taken off again: nothing to put back", not spool(s)["needs_return"])

# heavier than before: asked about, during a print as well
for job in ("idle", "running"):
    printer.state["job"]["state"] = job
    r = scan(full + 40)
    clock.go(5)
    hello(full + 40)
    pending = about(A)["pending"]
    ok(f"heavier, printer {job}: asks", r == {"weigh": "heavier"} and about(A)["why"] == "heavier" and pending["rest_g"] == 540
       and pending["before_g"] == 500 and spool(s)["remain_pct"] == 50, (r, pending))
    r = scales.take(A, s)
    ok("taken over", r["rest_g"] == 540 and spool(s)["remain_pct"] == 54, r)
    printer.state["job"]["state"] = "idle"
    for _ in range(5):
        clock.go(60)
        hello(full + 40)
    ok("stays so", about(A)["pending"] is None and spool(s)["remain_pct"] == 54, about(A)["pending"])
    taken_off()
    sql("UPDATE spools SET remain_pct=50 WHERE id=?", s)

# taken off, then the scale is off for days: when it comes back it does not put away what is in use
wr.keep(entry(A), at=None, back=None)
OTHER = "04FFEEDDCCBBAA"
slot = sql("SELECT id FROM slots LIMIT 1")[0]
t = new_spool(bambu_pla, remain_pct=50, tray_uid="NFC-" + OTHER, tag_uid=OTHER, slot_id=slot, needs_return=1)
scan(full, OTHER)
taken_off(16)
ok("goes back by itself in a while", [b["spool"] for b in entry(A).get("back") or []] == [t], entry(A).get("back"))
sql("UPDATE spools SET ams_slot='AMS 1 · Slot 1',printer_id='p9',ams_bound=1,needs_return=0 WHERE id=?", t)
clock.go(3 * 86400)
with db.session(write=True) as c:
    scales.amsmatch.taken_out(c, t)
events.clear()
hello()
ok("in the AMS meanwhile, now in the hand: left alone", (spool(t)["status"], spool(t)["needs_return"]) == ("in_use", 1)
   and not events, (spool(t), events))
readers.printers.pop("p9")

# calibrated anew: a weight from before does not count
wr.keep(entry(A), empties=None)
s = new_spool(bambu_pla, remain_pct=0)
scales.weigh(entry(A), s, brands.tare_g(spool(s)) - 13, show=True)
st = scales._state(A)
st["order"] = {"id": 5, "do": "calibrate", "g": 1000, "at": clock.time(), "state": "waiting", "loaded": True}
scales._order_result(entry(A), st, {"ack": 5, "ack_ok": True})
mark_empty(s)
ok("weighed before the calibration: not counted", not entry(A).get("empties"), entry(A).get("empties"))

# whatever is on the scale, the clock can show it
for kind in ("spool", "weighing", "weight", "empty", "done", "back", "new", "unknown", "error", "dried"):
    for title in ("A1", "S-1-1", "AMS 1-2", "EXT", "Regal Ä 3", "W" * 30, "", "€✓", "128"):
        for g in (0, 5, 742, 12345):
            for colors in ([], ["FF0000"], ["FF0000", "00FF00", "0000FF"]):
                view = {"k": kind, "c": colors, "t": title if kind != "weight" else "g", "s": title, "g": g, "st": True,
                        "p": min(100, g / 10), "w": "WEIGHS", "n": "PLA"}
                for draw in (clock_ng._payload, clock_ng._wide):
                    try:
                        good = bool(draw(view))
                        e = ""
                    except Exception as x:
                        good, e = False, repr(x)
                    if not good:
                        ok(f"clock: {draw.__name__} {kind} {title!r}", False, e)

done()
