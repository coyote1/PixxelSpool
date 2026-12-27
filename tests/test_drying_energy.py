"""What drying in the AMS costs: read from the meter, without the idle use and a print at the same meter; also over a restart or a gap."""
from helper import begin, done, mock_printer, ok
from filament_tool import amsdry, bambu, db, energy, settings, stats
from filament_tool.watcher import Watcher

begin(meters={"p1": "sensor.a", "x": "sensor.y"}, ams_meters={"p1:128": "sensor.ht", "p1": "sensor.x", "p1:0": "switch.z"},
      kwh_price=0.30)

conn = db.connect()
st = settings.load()
ok("settings", st["ams_meters"] == {"p1:128": "sensor.ht"} and st["meters"] == {"p1": "sensor.a"}, st["ams_meters"])
meter = {"sensor.a": 100.0, "sensor.ht": 5.0}
METER = {"p1": "sensor.a", "p1:128": "sensor.ht"}
online = [True]
read = lambda k: meter[METER[k]] if online[0] else None
now = [1_790_000_000.0]


def unit(i, left=0, own=False, temp=65, dur=8):
    return {"id": str(i), "info": "2003" if own else "1003", "dry_time": left,
            "dry_setting": {"dry_temperature": temp, "dry_duration": dur, "dry_filament": "PETG"}, "tray": []}


def told(*u, **k):
    return {"ams": {"ams": list(u)}, **k}


w = amsdry.Watch(read, lambda e: meter[e] if online[0] else None)


def go(minutes, p, printing=False, kw=0, ht=0, step=30):
    r = False
    for _ in range(int(minutes * 60 / step)):
        now[0] += step
        meter["sensor.a"] += kw * step / 3600
        meter["sensor.ht"] += ht * step / 3600
        r |= w.look(conn, "p1", "H2C", p() if callable(p) else p, printing, now[0])
    return r


rows = lambda: [dict(r) for r in conn.execute("SELECT * FROM dryings ORDER BY id")]
last = lambda: rows()[-1]
near = lambda a, b, t=.03: a is not None and abs(a - b) <= t * b
ok("units", [(u["unit"], u["name"], u["own"], bool(u["drying"])) for u in bambu.dry_units(told(unit(128, own=True),
        unit(0, 60)))] == [(0, "AMS 1", False, True), (128, "AMS HT 1", True, False)],
   bambu.dry_units(told(unit(128, own=True), unit(0, 60))))

# without a known idle use
go(1, told(unit(0)))
left = [120]


def p0():
    left[0] = max(1, left[0] - .5)
    return told(unit(0, left[0], dur=2))


ok("begin told", go(1, p0, kw=.1))
go(119, p0, kw=.1)
ok("end told", go(1, told(unit(0)), kw=.01))
r = last()
ok("idle unknown: all of it, estimated", near(r["kwh"], .2) and r["est"] == 1 and r["late"] == 0 and r["minutes"] in (119, 120, 121)
   and r["temp"] == 65 and r["filament"] == "PETG", r)
ok("cost", near(r["power_cost"], .06, .05), r["power_cost"])

# idle use is learned: not in the first 15 minutes, not while heating
idle = lambda: conn.execute("SELECT kwh,hours FROM energy_idle").fetchone()
go(10, told(unit(0)), kw=.01)
ok("rest first", idle() is None)
go(300, told(unit(0)), kw=.01)
ok("idle 10 W", near(amsdry.idle_kw(conn, "p1", "sensor.a"), .01, .06), dict(idle()))
x = idle()["hours"]
go(60, told(unit(0), bed_target_temper=60), kw=.3)
ok("heating is not idle", near(amsdry.idle_kw(conn, "p1", "sensor.a"), .01, .08) and idle()["hours"] - x < .2, dict(idle()))
go(60 * 90, told(unit(0)), kw=.01, step=120)
ok("looks back 72 idle", idle()["hours"] <= 72.5, dict(idle()))
left[0] = 240
go(240, lambda: told(unit(0, left.__setitem__(0, left[0] - .5) or left[0], dur=4)), kw=.11)
go(1, told(unit(0)), kw=.01)
r = last()
ok("idle taken off", near(r["kwh"], .4) and r["est"] == 0, r)

# print at the same meter
conn.execute("INSERT INTO energy (printer,task,entity,last,used,at) VALUES ('p1','t','sensor.a',?,0,?)",
             (meter["sensor.a"], now[0]))
left[0] = 180
d = lambda: told(unit(0, left.__setitem__(0, left[0] - .5) or left[0], dur=3))
go(60, d, kw=.11)
a = meter["sensor.a"]
go(60, d, True, kw=.35)
pr = conn.execute("SELECT used FROM energy").fetchone()[0]
go(60, d, kw=.11)
go(1, told(unit(0)), kw=.01)
r = last()
ok("during a print: usual power, estimated", near(r["kwh"], .3, .04) and r["est"] == 1, r)
ok("print gets that much less", near(-pr, .1, .05), pr)
conn.execute("DELETE FROM energy")

# own power supply
go(3, told(unit(0), unit(128, own=True)))
left[0] = 60
b = lambda: told(unit(0), unit(128, left.__setitem__(0, left[0] - .5) or left[0], own=True, temp=80, dur=1))
go(60, b, True, kw=.3, ht=.2)
go(1, told(unit(0), unit(128, own=True)), True)
r = last()
ok("own meter: exact also during a print", near(r["kwh"], .2) and r["est"] == 0 and r["ams"] == "AMS HT 1", r)
settings.save({"ams_meters": {}})
go(3, told(unit(0), unit(128, own=True)))
go(60, b)
left[0] = 60
go(60, b, kw=.1)
go(1, told(unit(0), unit(128, own=True)))
r = last()
ok("own supply without a meter: only the time", r["kwh"] is None and r["minutes"] > 55, r)
settings.save({"ams_meters": {"p1:128": "sensor.ht"}})

# two at once
go(3, told(unit(0), unit(1)))
go(60, told(unit(0, 60), unit(1, 60)), kw=.21)
go(1, told(unit(0), unit(1)), kw=.01)
r = rows()[-2:]
ok("two share", near(r[0]["kwh"], .1, .06) and near(r[1]["kwh"], .1, .06) and {x["ams"] for x in r} == {"AMS 1", "AMS 2"}, r)

# short
n = len(rows())
go(2, told(unit(0, 60)), kw=.1)
go(1, told(unit(0)))
ok("2 minutes: not kept", len(rows()) == n)

# restart
go(30, told(unit(0, 90, dur=2)), kw=.11)
w = amsdry.Watch(read, lambda e: meter[e])
now[0] += 300
meter["sensor.a"] += .11 / 12
go(25, told(unit(0, 55, dur=2)), kw=.11)
go(1, told(unit(0)))
r = last()
ok("restart: goes on", near(r["kwh"], .1, .05) and len(rows()) == n + 1 and not r["late"], r)
w = amsdry.Watch(read, lambda e: meter[e])
go(30, told(unit(0, 60, dur=8)), kw=.11)
go(1, told(unit(0)))
ok("start not seen", last()["late"] == 1, last())
w = amsdry.Watch(read, lambda e: meter[e])
go(30, told(unit(0, 478, dur=8)), kw=.11)
go(1, told(unit(0)))
ok("first look, but just begun", last()["late"] == 0, last())

# offline over the end
go(30, told(unit(0, 60, dur=2)), kw=.11)
meter["sensor.a"] += .11 * 1 + .01 * 4
now[0] += 5 * 3600
go(1, told(unit(0)), kw=.01)
r = last()
ok("off line over its end", near(r["minutes"], 90, .04) and near(r["kwh"], .15, .08) and r["est"] == 1, r)

# meter away, chosen late, begins at 0
go(20, told(unit(0)))
go(10, told(unit(0, 60)), kw=.11)
online[0] = False
go(20, told(unit(0, 50)), kw=.11)
online[0] = True
go(30, told(unit(0, 30)), kw=.11)
go(1, told(unit(0)))
ok("meter away meanwhile", near(last()["kwh"], .1, .06), last())
go(20, told(unit(0)))
go(20, told(unit(0, 60)), kw=.11)
meter["sensor.a"] = 0.001
go(40, told(unit(0, 30)), kw=.11)
go(1, told(unit(0)))
ok("meter begins again", near(last()["kwh"], .1, .08), last())
settings.save({"meters": {}})
go(20, told(unit(0)))
go(30, told(unit(0, 60)), kw=.11)
settings.save({"meters": {"p1": "sensor.a"}})
go(30, told(unit(0, 30)), kw=.11)
go(1, told(unit(0)))
ok("meter chosen meanwhile", near(last()["kwh"], .05, .08) and last()["late"] == 1, last())

# statistics
conn.execute("UPDATE dryings SET power_cost=NULL")
energy.fill(conn)
o = amsdry.overview(conn, "0000", "9999")
ok("overview", o["count"] == len(rows()) and o["measured"] == o["count"] - 1 and near(o["power"], o["kwh"] * .3, .05)
   and sum(v["count"] for v in o["months"].values()) == o["count"] and len(o["runs"]) == o["count"], o)
go(10, told(unit(0, 60)), kw=.11)
o = stats.overview(conn, "2000-01-01", "")
ok("statistics: running one listed, not added", o["dry"]["runs"][0]["ended"] is None and o["dry"]["runs"][0]["kwh"] > 0
   and o["dry"]["count"] == len(rows()) - 1 and any(x.get("dry_kwh") for x in o["months"]) and o["printers"] == ["H2C"],
   o["dry"]["runs"][:1])
ok("filter", stats.overview(conn, "2000-01-01", "", "A1")["dry"]["count"] == 0)
w.forget(conn, "p1")
ok("printer removed", last()["ended"] and not conn.execute("SELECT 1 FROM energy_idle").fetchone()
   and {r["pid"] for r in rows()} == {""})
conn.commit()

# through the notices thread
t = mock_printer("p1")
bambu.name_of = lambda p: "H2C"


class HA:
    state = {"energy": {"p1": 7.0}}


nw = Watcher(lambda: {"p1": t}, lambda p: "", lambda: HA, lambda p: None, lambda: None)


def report(**k):
    t.raw.setdefault("print", {}).update(k)
    t._changed()
    nw._printer("p1", t)


report(gcode_state="IDLE", ams={"ams": [unit(0)]})
report(ams={"ams": [unit(0, 60)]})
ok("notices thread", db.connect().execute("SELECT COUNT(*) FROM dryings WHERE ended IS NULL AND last=7.0").fetchone()[0] == 1,
   [dict(r) for r in db.connect().execute("SELECT * FROM dryings WHERE ended IS NULL")])
nw.forget("p1")
ok("forget", not db.connect().execute("SELECT 1 FROM dryings WHERE ended IS NULL").fetchone())

# away for 10 hours: the rest of the drying counts, what was dried afterwards does not
for name, after, news in (("another one runs", lambda: told(unit(128, 60, own=True, dur=8)), 1),
                          ("another one is over", lambda: told(unit(128, 0, own=True)), 0)):
    conn.execute("DELETE FROM dryings")
    w = amsdry.Watch(read, lambda e: meter[e])
    go(1, told(unit(128, 0, own=True)))
    left[0] = 120
    # 90 of 120 minutes seen: 0.15 kWh
    go(90, lambda: told(unit(128, left.__setitem__(0, left[0] - .5) or left[0], own=True, dur=2)), ht=.1)
    now[0] += 600 * 60
    meter["sensor.ht"] += .05 + .7  # the rest of it, and 7 hours of another drying
    w = amsdry.Watch(read, lambda e: meter[e])
    go(2, after())
    r = rows()
    ok("after a gap, " + name, near(r[0]["kwh"], .2) and near(r[0]["minutes"], 120) and r[0]["est"] == 1 and r[0]["ended"], r[0])
    ok("after a gap, the other one", len(r) == 1 + news and not (news and r[1]["ended"]), r)

done()
