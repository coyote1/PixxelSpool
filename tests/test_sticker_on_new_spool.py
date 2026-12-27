"""The NFC sticker of an empty spool goes onto a new one: the pages ask, nothing happens by itself, the old spool stays with
its history, and a phone finds the new spool by the old link until the sticker is written again."""
from helper import Client, Clock, begin, done, new_spool, ok
from filament_tool import db, main, scales, stickers, wireless_reader as wr
from filament_tool.api import machines, scans, spools

begin()
events = []
stickers.broadcast = scans.broadcast = spools.broadcast = lambda m: events.append(m)
clock = scales.time = Clock()
c = Client(main.app)
UID, OTHER = "04A1B2C3D4E5F6", "04112233445566"
scan = lambda uid=UID: (scans.on_tag({"plain": True, "uid": uid, "tray_uid": "NFC-" + uid}, "r1"), scans.last_scan)[1]
count = lambda: db.connect().execute("SELECT COUNT(*) FROM spools").fetchone()[0]
row = lambda i: dict(db.connect().execute("SELECT * FROM spools WHERE id = ?", (i,)).fetchone())
actions_of = lambda i: [r["action"] for r in db.connect().execute("SELECT action FROM events WHERE spool_id = ? ORDER BY id", (i,))]
add = lambda old, uid=UID, **k: c.post("/api/spools/manual", json={"product_id": row(old)["product_id"], "sticker": {"uid": uid, "from": old}, **k})


def link(uid, url, sid=None):
    with db.session(write=True) as conn:
        conn.execute("INSERT OR REPLACE INTO stickers (uid, url, spool_id) VALUES (?, ?, ?)", (uid, url, sid))


old = new_spool(tray_uid="NFC-" + UID, tag_uid=UID, remain_pct=30, opened_at="2026-01-01")
link(UID, f"http://192.0.2.9:8000/#spool={old}")
ok("not empty: known as ever", scan()["kind"] == "known")
r = add(old)
ok("not empty: refused, nothing added", r.status_code == 409 and count() == 1 and row(old)["tray_uid"] == "NFC-" + UID, r.text)
c.post(f"/api/spools/{old}/empty")
n = count()
r = scan()
ok("empty: the page learns which sticker", r["kind"] == "known" and r["sticker"] == UID and r["spool"]["status"] == "empty", r)
ok("nothing by itself", count() == n and row(old)["status"] == "empty" and row(old)["tray_uid"] == "NFC-" + UID)
had = actions_of(old)
r = add(old, price="19.99")
new = r.json()["id"]
ok("new spool with the sticker", r.status_code == 200 and new != old and r.json()["tray_uid"] == "NFC-" + UID and r.json()["price"] == 19.99
   and r.json()["product_id"] == row(old)["product_id"], r.text)
ok("the old one stays empty, with its history", row(old)["status"] == "empty" and row(old)["tray_uid"] is None
   and actions_of(old) == had + ["tag_released"], actions_of(old))
ok("other screens stop asking", {"type": "restuck", "id": old} in events)
ok("the AMS slot that fills up next gets the new one", machines.recent_plain["spool_id"] == new)
ok("scanned again: the new one", scan()["spool"]["id"] == new)
ok("answered on two screens: only one new spool", add(old).status_code == 409 and count() == n + 1)

# the link on the sticker
info = lambda i: c.get(f"/api/spools/{i}/stickers").json()
ok("its own link is to be written", stickers._jobs[UID]["url"].endswith(f"#spool={new}"), stickers._jobs)
ok("a phone goes on to the new one", info(old)["went_to"] == new and info(new)["went_to"] is None, info(old))
stickers._jobs.clear()
stickers.renew(UID, "http://192.0.2.9:8000/")
ok("written the next time it is placed", stickers._jobs[UID]["url"].endswith(f"/#spool={new}"), stickers._jobs)
stickers.fetch("r1", UID)
stickers.written("r1", UID, "ok")
ok("written: a label of the old one opens the old one", info(old)["went_to"] is None and info(new)["stickers"][0]["url"].endswith(f"#spool={new}"), info(old))
stickers.renew(UID, "http://192.0.2.9:8000/")
ok("not again", UID not in stickers._jobs)

# moved: the reader knows the new address; a name stays
base = lambda was, seen: [conn.execute("UPDATE stickers SET url = ? WHERE uid = ?", (was + "#spool=1", UID)), stickers._base(conn, seen)][1]
with db.session() as conn:
    kept = conn.execute("SELECT url FROM stickers WHERE uid = ?", (UID,)).fetchone()[0]
    ok("another number: the one the reader uses", base("http://192.0.2.10/", "http://192.0.2.77:8000/") == "http://192.0.2.77:8000/")
    ok("a name stays", base("https://spool.example.com/", "http://192.0.2.77:8000/") == "https://spool.example.com/")
    ok("a reader that goes by a name does not change a number", base("http://192.0.2.10/", "http://spool.example.com/") == "http://192.0.2.10/")
    ok("no reader: as before", base("http://192.0.2.10/", "") == "http://192.0.2.10/")
    conn.execute("UPDATE stickers SET url = ? WHERE uid = ?", (kept, UID))

# ran out, but not marked as empty yet
with db.session(write=True) as conn:
    conn.execute("UPDATE spools SET status = 'in_use', remain_pct = 0, ran_out = '2026-02-01 10:00:00' WHERE id = ?", (new,))
ok("used up: marked as empty with it", add(new).status_code == 200 and row(new)["status"] == "empty" and row(new)["tray_uid"] is None, row(new))

# beside the tag of a Bambu spool, which is fixed
bambu = new_spool(tray_uid="A" * 32, tag_uid="AABBCCDD")
link(OTHER, "", bambu)
c.post(f"/api/spools/{bambu}/empty")
ok("the tag of a Bambu spool can't move", add(bambu, "AABBCCDD").status_code == 409 and row(bambu)["tray_uid"] == "A" * 32)
r = add(bambu, OTHER)
ok("the sticker beside it can", r.status_code == 200 and r.json()["tray_uid"] == "NFC-" + OTHER and row(bambu)["tray_uid"] == "A" * 32 and not info(bambu)["stickers"], r.text)
n = count()
ok("without a sticker as ever", c.post("/api/spools/manual", json={"product_id": row(old)["product_id"]}).json()["tray_uid"] is None and count() == n + 1)

# it lies on a scale the whole time: the new spool gets the weight, only once it was added
me = wr.pair(wr.new_code()["code"], "Scale", "0.9.3-esphome", "PixxelScale neo (ESP32)")
H = {"Authorization": "Bearer " + me["token"]}
UID3 = "A1B2C3D4"


def hello():
    clock.go(70)
    c.post("/api/wreader/hello", json={"kind": "scale", "fw": "0.9.3", "hw": "PixxelScale neo", "nfc": True, "cell": "ok", "calibrated": True,
                                       "on": True, "grams": 1250, "steady": True, "uid": UID3}, headers=H)


gone = new_spool(tray_uid="NFC-" + UID3, tag_uid=UID3)
c.post(f"/api/spools/{gone}/empty")
n = count()
c.post("/api/wreader/scan", json={"uid": UID3}, headers=H)
hello()
c.post("/api/wreader/weight", json={"uid": UID3, "grams": 1250}, headers=H)
hello()
ok("only the scale: nothing by itself", count() == n and row(gone)["status"] == "empty" and row(gone)["measured_g"] is None, row(gone))
fresh = add(gone, UID3).json()["id"]
hello()
ok("the new one is weighed", row(fresh)["measured_g"] == 1250 and row(gone)["measured_g"] is None and wr.entry(me["id"])["on"]["spool"] == fresh,
   (row(fresh), wr.entry(me["id"])))
done()
