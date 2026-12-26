"""Several spools taken out of the AMS: the pixel clock names all of them in turn, not one after the time of the other."""
import time
from types import SimpleNamespace
from helper import begin, done, ok
from filament_tool import clock_back, clock_ng, clocks, db, logic, wireless_reader as wr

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
    slots = [x[0] for x in conn.execute("SELECT id FROM slots WHERE kind='cabinet' ORDER BY row, pos LIMIT 4")]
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
now[0] += 8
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

v = lambda t, c: {"k": "back", "c": [c], "t": t, "cn": "JADE WHITE", "cw": "WHITE", "m": [8, 11, 2, 3]}
for n in (1, 2, 4, 8, 12):
    several = {**v("A1", "FF0000"), "more": [v(f"B{i}", "0000FF") for i in range(1, n)]}
    for wide in (False, True):
        body = clock_ng.payload(several, wide)
        ok(f"{n} spools, wide {wide}: one small GIF", set(body) <= {"icon", "scroll"} and len(body["icon"]) < (16000 if wide else 7900), len(body["icon"]))
for w, h in ((32, 8), (52, 16)):
    pics, ms = clock_back.pages({**v("A1", "FF0000"), "more": [v("B2", "0000FF")]}, w, h)
    half = len(pics) // 2
    ok("each has the same time", len(pics) == len(ms) and ms[:half] == ms[half:] and sum(ms) == 2 * clock_back.SPOOL_MS)
    ok("first its color on the whole clock, then its name, then the slot that blinks", {c for r in pics[0] for c in r} == {(255, 0, 0)} and {c for r in pics[half] for c in r} == {(0, 0, 255)}
       and len({str(p) for p in pics[:half]}) == 4 and sum(a != b for x, y in zip(pics[2], pics[3]) for a, b in zip(x, y)) in (1, 2, 3, 4))
ok("each is seen twice", clocks.BACK_S * 1000 >= 2 * clock_back.SPOOL_MS)

# where the slot is: any storage, and codes of any length
for m, t in (([8, 11, 8, 11], "L-8-11"), ([1, 40, 1, 40], "B40"), ([40, 1, 40, 1], "S-40"), ([12, 18, 12, 18], "C-12-18"), ([1, 1, 1, 1], "X"), (None, "OVER-3"), ([8, 11, 1, 1], "")):
    for w, h in ((32, 8), (52, 16)):
        pics, _ = clock_back.pages({"k": "back", "c": [], "t": t, "cn": "", "cw": "", **({"m": m} if m else {})}, w, h)
        ok(f"{t} {m} on {w} x {h}", len(pics) == 8 and all(len(p) == h and {len(r) for r in p} == {w} for p in pics) and (not m or w - 1 < 32 and t == "C-12-18" or pics[0] != pics[1]))
with db.session(write=True) as conn:
    lay = [conn.execute("SELECT cabinet,row,pos FROM slots WHERE id=?", (s,)).fetchone() for s in slots]
    got = [clock_back.about(conn, logic.get_spool(conn, i), ["FFFFFF"]) for i in (1, 2)]
    ok("its row and column, and the color in a word", [g["m"][2:] for g in got] == [[x["row"], x["pos"] % 100] for x in lay[:2]] and got[0]["cw"] and got[0]["cn"], got)
    ok("no slot: no picture of the storage", "m" not in clock_back.about(conn, {"slot_id": None, "color_name": None}, []))
ok("the word its name ends with", [clock_back.one_word(n, [h], "de") for n, h in (("Absolutes Schwarz", "FFFFFF"), ("Jade-Weiß", "FFFFFF"), ("Kakaobraun", "6F5034"), ("Durchsichtig", "000000"), ("Lavendel", "7248BD"))]
   == ["SCHWARZ", "WEISS", "BRAUN", "KLAR", "LILA"] and clock_back.one_word("Arctic Whisper", ["9CDBD9", "FFFFFF"], "en") == "MULTI")
WANT = {"000000": "black", "FFFFFF": "white", "8E9089": "grey", "C12E1F": "red", "FF6A13": "orange", "FFC928": "yellow", "F4EE2A": "yellow", "00AE42": "green", "0086D6": "blue",
        "0A2989": "blue", "00B1B7": "cyan", "5E43B7": "purple", "EC008C": "pink", "F55A74": "red", "9D432C": "brown", "6F5034": "brown", "F7E6DE": "white", "D3B7A7": "beige", "AE835B": "brown"}
got = {h: clock_back.family([h]) for h in WANT}
ok("what one calls a color", all(got[h] in (w, "beige", "pink") if h in ("F7E6DE", "F55A74") else got[h] == w for h, w in WANT.items()), {h: (g, WANT[h]) for h, g in got.items() if g != WANT[h]})
ok("slots too long for 32 x 8 run through as text", "text" in clock_ng.payload({**v("KELLER-12", "FF0000"), "more": [v("B2", "0000FF")]}))
clocks._st.clear()
event(1, "from_ams")
event(2, "from_ams")
event(1, "empty", "")
ok("empty: it has no slot to go back to any more", show()[0] != slots[0] and [m["view"]["t"] for m in clocks._st[clk["id"]]["msgs"] if m["what"] == "back"] == [slots[1]]
   and "more" not in clocks._st[clk["id"]]["msgs"][0]["view"], clocks._st)
wr.keep(wr.entry(clk["id"]), clock={"mute": ["back"]})
clocks._st.clear()
for i in (1, 2, 3):
    event(i, "from_ams")
show()
ok("without its sound: also when another one joins", clocks.answer(wr.entry(clk["id"]))["show"].get("q") == 1)
event(1, "put_back", "")
show()
ok("and when one is put back", clocks.answer(wr.entry(clk["id"]))["show"].get("q") == 1)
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
