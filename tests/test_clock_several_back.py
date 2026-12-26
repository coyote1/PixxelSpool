"""Several spools taken out of the AMS: the pixel clock names all of them in turn, not one after the time of the other."""
import base64
import time
from types import SimpleNamespace
from helper import begin, done, ok
from filament_tool import clock_ng, clock_wide, clocks, db, logic, wireless_reader as wr

now = [1000.0]
begin()
clocks.time = SimpleNamespace(monotonic=lambda: now[0], time=time.time, localtime=time.localtime, sleep=time.sleep)
clock_ng.call = lambda *a, **k: {}
for r in list(wr.entries()):
    wr.remove(r["id"])
clk = wr.add_display("Clock", host="192.0.2.99", via="ng", clock={})
with db.session(write=True) as conn:
    conn.execute("DELETE FROM spools")
    pid = conn.execute("SELECT id FROM products LIMIT 1").fetchone()["id"]
    slots = [x[0] for x in conn.execute("SELECT id FROM slots LIMIT 4")]
    for i, slot in enumerate(slots, 1):
        conn.execute("INSERT INTO spools (id,product_id,status,slot_id,in_cabinet,remain_pct,created_at,updated_at) VALUES (?,?,'in_use',?,1,50,'2026-01-01','2026-01-01')", (i, pid, slot))
    clocks._event = conn.execute("SELECT COALESCE(MAX(id), 0) FROM events").fetchone()[0]


def event(sid, action, detail="to put back"):
    with db.session(write=True) as conn:
        logic.log(conn, sid, action, detail)


def show(look=True):
    if look:
        clocks._look_events(clocks._clocks())
    clocks._drop(clk["id"], lambda m: m["until"] is not None and m["until"] <= now[0])
    a = clocks.answer(wr.entry(clk["id"]))["show"]
    return a and [a["t"]] + [v["t"] for v in a.get("more") or []]


event(1, "from_ams")
ok("one spool", show() == [slots[0]])
one = clocks.answer(wr.entry(clk["id"]))["show"]["id"]
now[0] += 5
event(2, "from_ams")
ok("the second one joins at once", show() == slots[:2])
ok("and beeps", clocks.answer(wr.entry(clk["id"]))["show"]["id"] != one)
now[0] += 15
ok("their time starts over", show() == slots[:2])
now[0] += 6
ok("then both are gone", show() is None)

for i in (1, 2, 3, 4):
    event(i, "from_ams")
ok("four at once", show() == slots)
now[0] += 4 * clocks.BACK_S - 1
ok("each has its time", show() == slots)
event(2, "put_back", "")
ok("put back: no longer named", show() == [slots[0], slots[2], slots[3]])
event(1, "to_ams", "")
ok("in an AMS again: neither", show() == slots[2:])
event(3, "put_back", "")
ok("the last one alone, as ever", show() == slots[3:] and "more" not in clocks.answer(wr.entry(clk["id"]))["show"])
event(4, "put_back", "")
ok("all put away", show() is None)
event(1, "from_ams")
event(1, "from_ams")
ok("the same one twice", show() == slots[:1])

v = lambda t, c: {"k": "back", "c": [c], "t": t}
for n in (2, 4, 8):
    several = {**v("A1", "FF0000"), "more": [v(f"B{i}", "0000FF") for i in range(1, n)]}
    for wide in (False, True):
        body = clock_ng.payload(several, wide)
        ok(f"{n} spools, wide {wide}: one small GIF", set(body) <= {"icon", "scroll"} and len(base64.b64decode(body["icon"].split(",")[-1])) < 16000)
pics, ms = clock_wide.pages({**v("A1", "FF0000"), "more": [v("B2", "0000FF")]})
ok("the wide clock gives each the same time", len(pics) == len(ms) == 2 * clock_wide.FRAMES and pics[0] != pics[clock_wide.FRAMES])
ok("slots too long for 32 x 8 run through as text", "text" in clock_ng.payload({**v("KELLER-12", "FF0000"), "more": [v("B2", "0000FF")]}))
wr.keep(wr.entry(clk["id"]), clock={"back": 0})
clocks._st.clear()
event(1, "from_ams")
ok("switched off", show() is None)
wr.keep(wr.entry(clk["id"]), clock={"back": -1})
event(2, "from_ams")
event(3, "from_ams")
show()
ok("until the button: one message each, the clock keeps them", [m["hold"] for m in clocks._st[clk["id"]]["msgs"]] == [-1, -1])
done()
