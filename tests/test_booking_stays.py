"""A print booked on the spool that was in stays there, also when that spool goes elsewhere or another chip is read later."""
from helper import begin, clear, done, new_spool, ok, printer, prints, spool, step, tray, unit, watcher
from filament_tool import amsmatch, db, scales, wireless_reader as wr
from filament_tool.api import ams

begin()
E4 = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
J = dict(subtask_id="77", subtask_name="x", gcode_file="x.3mf", plate_idx=1)
S = "AMS 1 · Slot 1"
U = "CD" * 16
V = dict(id="254", tray_type="PLA", tray_color="FF0000FF", tray_info_idx="GFA00", tray_uuid="0" * 32, tag_uid="0" * 16, remain=0)
ent = lambda n: next(t for t in ams.view() if t["name"].startswith(n))


def put(s, n):
    return ams.spool_into_slot(s, {"entity": ent(n)["entity"], "printer": "t1"})


def bind(i):
    with db.session() as c:
        amsmatch.assign_ams(c, ent(S), i)


def booked(a, b):
    return [(d["spool_id"], d["grams"]) for d in prints()[0]["detail"]] == [(a, 240), (b, 160)]


def ext():
    clear()
    p, w = printer(), watcher()
    a = new_spool(remain_pct=30)
    b = new_spool()
    step(p, w, gcode_state="IDLE", ams=unit({"id": "0"}, *E4, bits="0"), vt_tray=V)
    p.file_weights = {ent("External")["name"]: 400}
    put(a, "External")
    step(p, w, gcode_state="PREPARE", mc_percent=0, mapping=[254], **J)
    step(p, w, gcode_state="RUNNING", mc_percent=50)
    put(b, "External")
    step(p, w, gcode_state="RUNNING", mc_percent=60)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    return a, b


a, b = ext()
half = [(d["spool_id"], d["grams"]) for d in prints()[0]["detail"]]
rest = spool(b)["remain_pct"]
assert [x[0] for x in half] == [a, b] and rest < 100, (half, rest)
same = lambda a, b: [(d["spool_id"], d["grams"]) for d in prints()[0]["detail"]] == [(a, half[0][1]),
        (b, half[1][1])] and spool(b)["remain_pct"] == rest and bool(spool(b)["opened_at"])
put(b, "AMS 1 · Slot 2")
ok("tapped for an AMS slot", same(a, b), (prints(), spool(b)))
a, b = ext()
r = wr.entry(wr.pair(wr.new_code()["code"], "Scale", "0.9.4-esphome", "neo")["id"])
wr.keep(r, kind="scale", at={"printer": "t1", "slot": ent("External")["name"]}, on={"uid": "", "tray": "", "spool": b, "g": 1000})
scales.place(r["id"], None)
ok("the scale stands elsewhere", same(a, b) and not spool(b)["ams_slot"], (prints(), spool(b)))


def refill():
    clear()
    p, w = printer(), watcher()
    a = new_spool(remain_pct=100)
    b = new_spool()
    r = new_spool(tray_uid=U, remain_pct=70)
    p.file_weights = {S: 400}
    step(p, w, gcode_state="IDLE", ams=unit(tray(0), *E4, bits="1"))
    bind(a)
    step(p, w, gcode_state="PREPARE", mc_percent=0, mapping=[0], **J)
    step(p, w, gcode_state="RUNNING", mc_percent=50)
    step(p, w, ams=unit({"id": "0"}, *E4, bits="0"), gcode_state="PAUSE", mc_percent=50)
    step(p, w, ams=unit(tray(0), *E4, bits="1"))
    bind(b)
    step(p, w, gcode_state="RUNNING", mc_percent=60)
    step(p, w, gcode_state="FINISH", mc_percent=100)
    assert booked(a, b), prints()
    return p, w, a, b, r


def later(h):
    with db.session() as c:
        c.execute("UPDATE prints SET ts=datetime('now','localtime',?)", (f"-{h} hours",))
        c.execute("UPDATE events SET ts=datetime('now','localtime',?)", (f"-{h+1} hours",))


p, w, a, b, r = refill()
later(10)
p, w = printer(), watcher()
step(p, w, gcode_state="IDLE", ams=unit(tray(0, U, remain=70), *E4, bits="1"))
with db.session() as c:
    back = c.execute("SELECT needs_return FROM spools WHERE id=?", (b,)).fetchone()[0]
ok("another spool put in over night, nobody saw it", booked(a, b) and spool(b)["remain_pct"] == 84 and not spool(b)["ams_slot"]
   and back and spool(r)["ams_slot"] == S, (prints(), spool(b), back))

# still undone: a guess that was wrong
p, w, a, b, r = refill()
step(p, w, ams=unit(tray(0, U, remain=70), *E4, bits="1"))
ok("chip read right after the print: corrected", booked(a, r) and spool(b)["remain_pct"] is None, (prints(), spool(b)))
p, w, a, b, r = refill()
later(10)
with db.session() as c:
    amsmatch.unassign_ams(c, b)
ok("assignment undone by the user", [d["spool_id"] for d in prints()[0]["detail"]] == [a, None] and spool(b)["remain_pct"] is None,
   (prints(), spool(b)))

done()
