"""NFC stickers: what is written on them and when, by wireless readers and the USB reader, for spools and colors."""
from helper import new_spool, begin, done, ok, refused
from filament_tool import actions, clocks, db, logic, reader, scales, scanning, stickers, wireless_reader
from filament_tool.api import audit, catalog, readers, scans, spools

begin()
events = []
stickers.broadcast = scans.broadcast = spools.broadcast = lambda m: events.append(m)


class NTAG:
    """a sticker: 4 bytes a page"""
    def __init__(s, size=0x12, lock=0, cc=0xE1):
        s.m = [bytes(4)] * 45
        s.m[2] = bytes([0, 0, lock, 0])
        s.m[3] = bytes([cc, 0x10, size, 0])
        s.fail = 0
    def read(s, p):
        return b"".join(s.m[p:p + 4])
    def put(s, p, d):
        assert p >= 4 and len(d) == 4
        if s.fail:
            s.fail -= 1
            raise RuntimeError("lifted")
        s.m[p] = bytes(d)


n = stickers.ndef("http://192.0.2.100:8000/#color=12")
body = b"192.0.2.100:8000/#color=12"
ok("ndef", n[:7] == bytes([3, len(body) + 5, 0xD1, 1, len(body) + 1, 0x55, 3]) and n[7:7 + len(body)] == body
   and n[7 + len(body)] == 0xFE and len(n) % 4 == 0, n)
ok("https", stickers.ndef("https://x/#spool=1")[6] == 4)
t = NTAG()
ok("write", stickers.write(n, t.read, t.put) == "ok" and b"".join(t.m[4:])[:len(n)] == n)
ok("rewrite shorter", stickers.write(stickers.ndef("http://a/#spool=1"), t.read, t.put) == "ok")
ok("locked", stickers.write(n, (x := NTAG(lock=0x10)).read, x.put) == "locked")
ok("format", stickers.write(n, (x := NTAG(cc=0)).read, x.put) == "format")
ok("size", stickers.write(n, (x := NTAG(size=2)).read, x.put) == "size")

# a maker's data further back: a link that is long enough to reach it is not written, a shorter one leaves it as it is
long, short = stickers.ndef("https://filament.my-home.example/pixxelspool/#spool=123"), stickers.ndef("http://192.0.2.100:8000/#spool=12")
for name, first in (("nothing", bytes(4)), ("empty", b"\x03\x00\xFE\x00"), ("new", b"\x01\x03\xA0\x0C\x34\x03\x00\xFE"), ("a link", stickers.ndef("https://maker.example/"))):
    x = NTAG()
    x.m[4:4 + len(first) // 4] = [first[i:i + 4] for i in range(0, len(first), 4)]
    x.m[16:18] = [b"\x36\xEE\xEE\xEE", b"\xEE\x00\x01\x02"]
    was = list(x.m)
    ok(f"maker's data behind {name} stays", stickers.write(long, x.read, x.put) == "used" and x.m == was, x.m[4:19])
    ok(f"short link before it, {name}", stickers.write(short, x.read, x.put) == "ok" and x.m[16:18] == was[16:18])
x = NTAG()
ok("long, short, long again", [stickers.write(d, x.read, x.put) for d in (long, short, long)] == ["ok"] * 3)
for torn in range(1, len(long) // 4 + 2):       # lifted after so many pages: written the next time
    x, n_put = NTAG(), 0

    def put(p, d):
        global n_put
        n_put += 1
        if n_put > torn:
            raise RuntimeError("lifted")
        x.put(p, d)
    try:
        stickers.write(long, x.read, put)
    except RuntimeError:
        pass
    ok(f"lifted after {torn} pages", stickers.write(long, x.read, x.put) == "ok", x.m[4:19])
with db.session() as c:
    pid = c.execute("SELECT id FROM products WHERE bambu_no IS NOT NULL LIMIT 1").fetchone()["id"]
    pid2 = c.execute("SELECT id FROM products WHERE id != ? LIMIT 1", (pid,)).fetchone()["id"]
    c.execute("INSERT INTO spools (product_id) VALUES (?)", (pid,))
    sid = c.execute("SELECT MAX(id) m FROM spools").fetchone()["m"]
A, B = "04A1B2C3D4E5F6", "04FFEEDDCCBBAA"
tag = lambda u: reader.plain_tag(bytes.fromhex(u))
U = "http://192.0.2.100:8000/#"
R = {"id": "r1", "kind": "reader", "fw": "0.5.7-esphome"}
O = {"id": "r0", "kind": "reader", "fw": "0.5.6-esphome"}
ok("versions", wireless_reader.writes_stickers(R) and not wireless_reader.writes_stickers(O)
   and wireless_reader.writes_stickers({"kind": "scale", "fw": "0.9.4-esphome"})
   and not wireless_reader.writes_stickers({"kind": "scale", "fw": "0.9.3-esphome"})
   and not wireless_reader.writes_stickers({"kind": "clock", "fw": "9.9.9-esphome"}))

# color sample
stickers.expect("color", pid, U + f"color={pid}")
ok("waiting", stickers.waiting())
scans.on_tag(tag(A), "r1")
r = scans.last_scan
ok("sample bound", r["kind"] == "sample" and r["product"]["id"] == pid and r["count"] >= 1 and r["fresh"], r)
w = stickers.for_wireless(R, A)
ok("link handed out", w.get("write_uid") == A and bytes.fromhex(w["write"]) == stickers.ndef(U + f"color={pid}"), w)
ok("not twice", stickers.for_wireless(R, A) == {})
ok("other reader's word ignored", stickers.written("rX", A, "ok") is None and A in stickers._jobs)
stickers.written("r1", A, "moved")
ok("moved: again", events[-1]["state"] == "moved" and stickers.for_wireless(R).get("write_uid") == A)
stickers.written("r1", A, "ok")
with db.session() as c:
    ok("url kept", stickers.of_color(c, pid) == [{"uid": A, "url": U + f"color={pid}"}], stickers.of_color(c, pid))
ok("told", events[-1] == {"type": "sticker", "what": "color", "id": pid, "state": "ok"}, events[-1])
ok("nothing left", stickers.for_wireless(R, A) == {})
scans.on_tag(tag(A), "r1")
ok("scan opens the color", scans.last_scan["kind"] == "sample" and "fresh" not in scans.last_scan)
ok("clock", clocks._scan_view(scans.last_scan)["k"] in ("spool", "empty"))

# another color takes the sticker, but not without a question
stickers.expect("color", pid2, U + f"color={pid2}")
scans.on_tag(tag(A), "r0")
with db.session() as c:
    ok("asked first", (scans.last_scan["kind"], scans.last_scan["product"]["id"], scans.last_scan["uid"]) == ("sample", pid, A)
       and scans.last_scan.get("msg") and stickers.of_color(c, pid) and not stickers.of_color(c, pid2), scans.last_scan)
    ok("released", scanning.release_sticker(c, A) == (A, None))
stickers.expect("color", pid2, U + f"color={pid2}")
scans.on_tag(tag(A), "r0")
ok("moved to another color", scans.last_scan["product"]["id"] == pid2)
ok("old firmware", stickers.for_wireless(O, A) == {} and events[-1]["state"] == "old")

# spool
stickers.expect("spool", sid, U + f"spool={sid}")
scans.on_tag(tag(A), "r1")
ok("a sample stays one until asked", scans.last_scan["kind"] == "sample" and scans.last_scan.get("msg"), scans.last_scan)
with db.session() as c:
    scanning.release_sticker(c, A)
stickers.expect("spool", sid, U + f"spool={sid}")
scans.on_tag(tag(A), "r1")
ok("linked to the spool", scans.last_scan["kind"] == "linked" and scans.last_scan["spool"]["id"] == sid, scans.last_scan)
with db.session() as c:
    ok("no sample any more", stickers.of_color(c, pid2) == [])
w = stickers.for_wireless(R, A)
ok("spool link", bytes.fromhex(w["write"]) == stickers.ndef(U + f"spool={sid}"))
stickers.written("r1", A, "ok")
with db.session() as c:
    ok("spool link kept", stickers.link_of(c, A) == U + f"spool={sid}")
scans.on_tag(tag(A), "r1")
ok("known", scans.last_scan["kind"] == "known")
stickers.expect("color", pid, U)
scans.on_tag(tag(A), "r1")
ok("a spool's sticker is no sample", scans.last_scan["kind"] == "known" and scans.last_scan.get("msg"), scans.last_scan)
ok("nothing to write", stickers.for_wireless(R, A) == {})
scans.on_tag(tag(B), "r1")
ok("unknown sticker as before", scans.last_scan["kind"] == "plain")
with db.session() as c:
    scanning.unlink_plain(c, sid)
    ok("unlinked", stickers.link_of(c, A) == "")

# stock check: a sample is no finding
stickers.expect("color", pid, U + "color=1")
scans.on_tag(tag(B), "r1")
seen = []
keep = audit.scan
audit.scan = lambda t: seen.append(t)
audit.walk["active"] = True
scans.on_tag(tag(B), "r1")
ok("sample during a stock check", not seen and scans.last_scan["kind"] == "sample")
scans.on_tag(tag(A), "r1")
ok("other sticker goes there", len(seen) == 1)
audit.walk["active"] = False
audit.scan = keep

# usb reader
n0 = NTAG()


class Back:
    kind = "usb"
    name = "x"
    tries = 0
    def write(s, uid, data):
        s.tries += 1
        if s.tries == 1:
            raise RuntimeError("lifted")
        return stickers.write(data, n0.read, n0.put)


stickers._jobs.clear()
stickers.queue(B, "color", pid, U + f"color={pid}")
th = reader.ReaderThread(lambda t: None, lambda a, b: None)
b = Back()
th._write_link(b, bytes.fromhex(B))
ok("usb writes", b.tries == 2 and events[-1]["state"] == "ok" and b"#color=" in b"".join(n0.m))
th._write_link(b, bytes.fromhex(B))
ok("usb once", b.tries == 2)


# what a maker stored stays
def with_(*pages):
    x = NTAG()
    for i, p in enumerate(pages):
        x.m[4 + i] = bytes.fromhex(p)
    return x


for name, p, want in (("new 215", ("0300FE00",), "ok"), ("new 213", ("0103A00C", "340300FE"), "ok"),
                      ("213 with link", ("0103A00C", "34030FD1", "010B5503"), "ok"),
                      ("empty record", ("0303D000", "00FE0000"), "ok"), ("anycubic", ("7B006500", "53484142"), "used"),
                      ("json", ("0340D210", "2C617070"), "used"), ("text", ("0310D101", "0C540265"), "used"),
                      ("later data", ("00000000", "12345678"), "used")):
    x = with_(*p)
    before = list(x.m)
    r = stickers.write(n, x.read, x.put)
    ok("maker: " + name, r == want and (want == "ok" or x.m == before), r)

# a sticker from before gets its link when it is placed
C = "04112233445566"
with db.session() as c:
    c.execute("DELETE FROM stickers")
    c.execute("UPDATE spools SET tray_uid=? WHERE id=?", ("NFC-" + C, sid))
stickers._jobs.clear()
stickers._seen.clear()
stickers._order.clear()
events.clear()


class Request:
    headers = {"host": "192.0.2.9:8000"}
    client = None
    class url:
        scheme = "http"


readers._wreader_auth = lambda r: (cur, None)
wireless_reader.seen = lambda r: None
wireless_reader.parse_scan = lambda p: tag(p["uid"])
cur = O
r = readers.wreader_scan(Request, {"uid": C})
ok("old firmware says nothing", "write" not in r and not any(e["type"] == "sticker" for e in events), (r, events))
cur = R
r = readers.wreader_scan(Request, {"uid": C})
ok("auto", bytes.fromhex(r.get("write", "")) == stickers.ndef(f"http://192.0.2.9:8000/#spool={sid}") and r["kind"] == "known", r)
ok("no waiting for it", not stickers.waiting(C))
readers.wreader_scan(Request, {"uid": C, "written": "moved"})
ok("moved is silent", not any(e["type"] == "sticker" for e in events))
r = readers.wreader_scan(Request, {"uid": C})
ok("next try", "write" in r, r)
readers.wreader_scan(Request, {"uid": C, "written": "ok"})
ok("told", events[-1].get("state") == "ok", events[-1])
r = readers.wreader_scan(Request, {"uid": C})
ok("once", "write" not in r, r)
with db.session() as c:
    c.execute("DELETE FROM stickers")
    c.execute("INSERT INTO stickers(uid,url) VALUES('04','https://spool.example.ts.net/#spool=1')")
r = readers.wreader_scan(Request, {"uid": C})
ok("address as before", bytes.fromhex(r["write"]) == stickers.ndef(f"https://spool.example.ts.net/#spool={sid}"), r)
readers.wreader_scan(Request, {"uid": C, "written": "used"})
ok("used told", events[-1].get("state") == "used")
r = readers.wreader_scan(Request, {"uid": C})
ok("used: left alone", "write" not in r, r)
with db.session() as c:
    c.execute("DELETE FROM stickers")
    c.execute("INSERT INTO stickers(uid,product_id) VALUES(?,?)", (B, pid))
r = readers.wreader_scan(Request, {"uid": B})
ok("sample too", bytes.fromhex(r.get("write", "")) == stickers.ndef(f"http://192.0.2.9:8000/#color={pid}"), r)
readers.wreader_scan(Request, {"uid": B, "written": "locked"})
with db.session() as c:
    ok("sample: no link shown", stickers.of_color(c, pid) == [{"uid": B, "url": ""}])
r = readers.wreader_scan(Request, {"uid": "04999999999999"})
ok("unknown one stays", "write" not in r and r["kind"] == "plain", r)
with db.session() as c:
    c.execute("DELETE FROM stickers")
stickers._jobs.clear()
stickers.host.lan_ip = lambda: "192.0.2.7"
scans.on_tag(tag(C))
ok("usb without a page", not stickers._jobs)
stickers.port = 8000
scans.on_tag(tag(C))
ok("usb", stickers._jobs[C]["url"] == f"http://192.0.2.7:8000/#spool={sid}")

# a sticker beside a Bambu tag
D = "04AABBCCDDEE01"
BT = "F" * 32
clocks.scanned = lambda *a, **k: None
with db.session() as c:
    c.execute("INSERT INTO spools (product_id,tray_uid,tag_uid,status) VALUES (?,?,'AABBCCDD','stored')", (pid, BT))
    bid = c.execute("SELECT MAX(id) m FROM spools").fetchone()["m"]


class Request2(Request):
    scope = {"server": ("0.0.0.0", 8000)}


spools.pages.label_bases = lambda r, x: (None, "http://192.0.2.9:8000/", None)
r = spools.spool_sticker_add(Request2, bid, {})
ok("next sticker is for it", spools.spool_stickers(Request2, bid)["bambu"] and r["waiting"] and stickers.waiting(), r)
went = []
scans.machines.may_go_in = lambda i, *a: went.append(i)
r = readers.wreader_scan(Request, {"uid": D})
ok("bound and written", r["kind"] == "known" and bytes.fromhex(r.get("write",
                                                                     "")) == stickers.ndef(f"http://192.0.2.9:8000/#spool={bid}"),
   r)
readers.wreader_scan(Request, {"uid": D, "written": "ok"})
with db.session() as c:
    ok("tag untouched", c.execute("SELECT tray_uid FROM spools WHERE id=?", (bid,)).fetchone()["tray_uid"] == BT
       and stickers.link_of(c, D).endswith(f"#spool={bid}") and c.execute("SELECT spool_id FROM stickers WHERE uid=?",
            (D,)).fetchone()["spool_id"] == bid)
r = readers.wreader_scan(Request, {"uid": D})
ok("opens it", r["kind"] == "known" and "write" not in r and scans.last_scan["spool"]["id"] == bid, r)
ok("the AMS reads it itself", not went, went)
ok("scale", scales._by_tag("", D) == bid and scales._by_tag("NFC-" + D, D) == bid)
seen = []
audit.scan = lambda t: seen.append(t)
audit.walk["active"] = True
scans.on_tag(tag(D))
ok("stock check finds the spool", seen and seen[0]["tray_uid"] == BT, seen)
audit.walk["active"] = False
audit.scan = keep
with db.session() as c:
    c.execute("UPDATE spools SET tray_uid=NULL,tag_uid=NULL WHERE id=?", (sid,))
    c.execute("DELETE FROM stickers WHERE uid=?", (C,))
spools.spool_sticker_add(Request2, sid, {})
r = readers.wreader_scan(Request, {"uid": D})
ok("beside another spool's Bambu tag: it stays there until asked", "write" not in r and scans.last_scan.get("msg") and scans.last_scan["uid"] == D
   and scans.last_scan["spool"]["id"] == bid, scans.last_scan)
with db.session() as c:
    scanning.release_sticker(c, D)
spools.spool_sticker_add(Request2, sid, {})
r = readers.wreader_scan(Request, {"uid": D})
ok("moves to another spool", r["kind"] == "linked" and scans.last_scan["spool"]["id"] == sid, r)
with db.session() as c:
    ok("not there any more", c.execute("SELECT COUNT(*) n FROM stickers WHERE spool_id=?", (bid,)).fetchone()["n"] == 0)
spools.spool_sticker_add(Request2, bid, {})
r = readers.wreader_scan(Request, {"uid": D})
ok("one of another spool stays there", scans.last_scan.get("msg") and scans.last_scan["spool"]["id"] == sid, scans.last_scan)
g = spools.spool_stickers(Request2, sid)
ok("list", g["stickers"] == [{"uid": D, "url": "", "missing": True}] and not g["bambu"], g)

# linked, but its link for phones is not on it yet: the card of the spool says so, and when it was taken away too early
def missing():
    with db.session() as c:
        return logic.get_spool(c, sid)["link_missing"]
state = lambda: [e["state"] for e in events if e["type"] == "sticker"]
del events[:]
ok("the spool knows that it is missing", missing() == 1, missing())
for _ in range(2):
    readers.wreader_scan(Request, {"uid": D, "written": "away"})
ok("taken away: said once, still to be written", state() == ["away"] and D in stickers._jobs, events)
readers.wreader_scan(Request, {"uid": D})
readers.wreader_scan(Request, {"uid": D, "written": "gone"})
ok("placed and taken away again: said again", state() == ["away"] * 2 and D in stickers._jobs, events)
stickers._jobs[D]["auto"] = True
stickers._jobs[D].pop("away")
readers.wreader_scan(Request, {"uid": D, "written": "away"})
ok("nobody asked, but it never had a link: said as well", state() == ["away"] * 3, events)
stickers._jobs[D].pop("auto"); stickers._jobs[D].pop("away", None)
E1 = "04C0C0C0C0C0C1"
r = readers.wreader_scan(Request, {"uid": E1})
ok("a new sticker: the reader asks for its link every few seconds", r["kind"] == "plain" and r["soon"] is True, r)
readers.wreader_scan(Request, {"uid": D})
ok("the page knows which sticker it was", scans.last_scan["uid"] == D, scans.last_scan)
ok("one is enough", refused(spools.spool_sticker_add, Request2, sid, {}))
del events[:]
spools.spool_sticker_add(Request2, sid, {"uid": D})
readers.wreader_scan(Request, {"uid": D, "written": "away"})
ok("to be written again, not placed yet: no news", state() == [] and D in stickers._jobs, events)
readers.wreader_scan(Request, {"uid": D, "written": "lost"})
ok("placed and taken away", state() == ["away"], events)
r = readers.wreader_scan(Request, {"uid": D})
ok("placed again: written without asking for it anew", r.get("write_uid") == D and r["soon"] is True, r)
readers.wreader_scan(Request, {"uid": D, "written": "ok"})
ok("written: nothing is missing any more", missing() is None and state()[-1] == "ok", events)
ok("list with link", spools.spool_stickers(Request2, sid)["stickers"][0]["url"] == spools.spool_stickers(Request2, sid)["url"])
stickers._jobs.clear()
r = spools.spool_sticker_add(Request2, sid, {"uid": D})
r = readers.wreader_scan(Request, {"uid": D})
ok("write again", "write" in r, r)
ok("not a strange one", refused(spools.spool_sticker_add, Request2, sid, {"uid": "04"}))
r = spools.spool_sticker_remove(Request2, sid, D)
ok("unlinked by window", r["stickers"] == [])
# "Write again" is open and another sticker lies there: it can be used for this spool, whatever it is on
X, Y = "04AABBCCDDEE0A", "04AABBCCDDEE0B"


def took(name, call, uid, what, ref):
    stickers._jobs.clear()
    got = call(Request2, ref, {"take": uid})
    r = readers.wreader_scan(Request, {"uid": uid})
    ok(name + ": here now, and written", got["waiting"] and bytes.fromhex(r.get("write", "")) == stickers.ndef(f"http://192.0.2.9:8000/#{what}={ref}"), r)
    readers.wreader_scan(Request, {"uid": uid, "written": "ok"})


on = lambda i: [x["uid"] for x in spools.spool_stickers(Request2, i)["stickers"]]
took("a new one", spools.spool_sticker_add, X, "spool", sid)
# everything that went by the sticker goes by its new spool: the next AMS slot, the scale it hangs on, the link asked for before
went.clear()
off, moved = [], []
scans.machines.not_waiting = lambda i: off.append(i)
scales.sticker_moved = lambda u: moved.append(u)
spools.spool_sticker_add(Request2, sid, {"uid": X})      # "Write again", then another one lies there
took("another one instead", spools.spool_sticker_add, Y, "spool", sid)
r = readers.wreader_scan(Request, {"uid": X})
ok("the one before is not written any more", r["kind"] == "plain" and "write" not in r, r)
ok("the AMS slot is for its spool", went and set(went) == {sid} and moved == [Y] and not off, (went, moved, off))
took("back", spools.spool_sticker_add, X, "spool", sid)
spools.spool_sticker_add(Request2, sid, {"uid": X})
spools.spool_sticker_remove(Request2, sid, X)
r = readers.wreader_scan(Request, {"uid": X})
ok("unlinked: not written any more", r["kind"] == "plain" and "write" not in r, r)
took("a new one again", spools.spool_sticker_add, X, "spool", sid)
took("a Bambu spool takes it over", spools.spool_sticker_add, X, "spool", bid)
ok("... the AMS reads that one itself", off == [sid], off)
ok("... not on the other one any more", (on(sid), on(bid)) == ([], [X]), (on(sid), on(bid)))
took("a second one there", spools.spool_sticker_add, Y, "spool", bid)
ok("... both", on(bid) == [X, Y], on(bid))
took("from the Bambu spool", spools.spool_sticker_add, X, "spool", sid)
took("instead of the one it has", spools.spool_sticker_add, Y, "spool", sid)
ok("... only one", (on(sid), on(bid)) == ([Y], []), (on(sid), on(bid)))
r = readers.wreader_scan(Request, {"uid": X})
ok("the one before is free", r["kind"] == "plain" and "write" not in r, r)
took("its own one: written again", spools.spool_sticker_add, Y, "spool", sid)
took("onto a color sample", catalog.color_sticker_add, Y, "color", pid)
ok("... off the spool", on(sid) == [] and Y in [x["uid"] for x in catalog.color_stickers(Request2, pid)["stickers"]], on(sid))
took("and back", spools.spool_sticker_add, Y, "spool", sid)
ok("... off the sample", Y not in [x["uid"] for x in catalog.color_stickers(Request2, pid)["stickers"]])
ok("no number: refused, nothing changed", refused(spools.spool_sticker_add, Request2, sid, {"take": "NFC-1"}) and on(sid) == [Y], on(sid))
# a link that still waits for its sticker, and the sticker goes: nothing is written on it any more
place = lambda u: readers.wreader_scan(Request, {"uid": u})
spools.spool_sticker_add(Request2, sid, {"uid": Y})     # "Write again", but the other one lies there: "Use it here"
spools.spool_sticker_add(Request2, sid, {"take": X})
r = place(Y)
ok("replaced by another one: no link of that spool on it", r["kind"] == "plain" and "write" not in r, r)
ok("... it is on the new one", "write" in place(X) and on(sid) == [X], on(sid))
stickers._jobs.clear()
spools.spool_sticker_add(Request2, sid, {"uid": X})
spools.spool_sticker_remove(Request2, sid, X)
ok("unlinked meanwhile: no link", "write" not in place(X))
for what, api, undo in (("beside a Bambu tag", spools.spool_sticker_add, lambda: spools.spool_sticker_remove(Request2, bid, X)), ("color sample", catalog.color_sticker_add, lambda: catalog.color_sticker_remove(Request2, pid, X))):
    ref = pid if api is catalog.color_sticker_add else bid
    api(Request2, ref, {"take": X})
    ok(what + ": written", "write" in place(X))
    stickers._jobs.clear()
    api(Request2, ref, {"uid": X})
    undo()
    ok(what + ", unlinked: no link", "write" not in place(X))
spools.spool_sticker_add(Request2, sid, {"take": Y})
stickers._jobs.clear()
spools.spool_sticker_remove(Request2, sid, Y)
E1 = "04AABBCCDDEE02"
spools.spool_sticker_add(Request2, bid, {})
readers.wreader_scan(Request, {"uid": E1})
d = spools.spool_stickers(Request2, bid)
ok("beside: listed", [x["uid"] for x in d["stickers"]] == [E1], d)
ok("beside: unlinked", spools.spool_sticker_remove(Request2, bid, E1)["stickers"] == [])
spools.spool_sticker_add(Request2, bid, {})
readers.wreader_scan(Request, {"uid": E1})
with db.session() as c:
    ok("there", c.execute("SELECT 1 FROM stickers WHERE spool_id=?", (bid,)).fetchone())
    actions.delete_spool(c, bid)
    ok("gone with its spool", not c.execute("SELECT 1 FROM stickers WHERE spool_id=?", (bid,)).fetchone())


class Jobs(dict):       # another reader asks the moment the link is in the list
    def __setitem__(self, uid, job):
        first.append(dict(job))
        super().__setitem__(uid, job)


first, stickers._jobs = [], Jobs()
new_spool(tray_uid="NFC-04AABBCCDDEE03", tag_uid="04AABBCCDDEE03")
stickers.renew("04AABBCCDDEE03", "http://192.0.2.1:8000/")
ok("nobody asked for this link: known from the first moment", len(first) == 1 and first[0].get("auto") is True, first)

done()
