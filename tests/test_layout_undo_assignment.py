"""Slot codes change while a spool assigned by hand is in the AMS and gave its slot free: taken back, it lies where it lay before,
not in the slot of another storage that has the old code now."""
from helper import Client, begin, done, ok
from filament_tool import amsmatch, db, main, settings, shelves

begin()
c = Client(main.app)
one = settings.load()["cabinets"][0]
r = c.post("/api/layout", json={"cabinets": [one, {**one, "key": "", "code": "ZZ", "name": "Second"}]})
ok("two storages", r.status_code == 200 and r.json()["ok"], r.text[:200])
settings.save({"ams_frees": True})
with db.session(write=True) as conn:
    pid = conn.execute("SELECT id FROM products LIMIT 1").fetchone()[0]
    slots = [r[0] for r in conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY cabinet, row, pos")]
    old = slots[4]
    where = tuple(conn.execute("SELECT cabinet, row, pos FROM slots WHERE id = ?", (old,)).fetchone())
    sid = conn.execute("INSERT INTO spools (product_id, status, slot_id, in_cabinet) VALUES (?, 'stored', ?, 1)", (pid, old)).lastrowid
    conn.execute("UPDATE spools SET ams_prev = 'stored@' || slot_id, status = 'in_use', ams_slot = 'AMS 1 · Slot 1', printer_id = 'p1', ams_bound = 1 WHERE id = ?", (sid,))
    shelves.ams_free_slot(conn, sid)
a, b = settings.load()["cabinets"][:2]
r = c.post("/api/layout", json={"cabinets": [{**a, "code": b["code"]}, {**b, "code": a["code"]}]})
ok("the codes of the two storages are swapped", r.status_code == 200 and r.json()["ok"], r.text[:200])
with db.session(write=True) as conn:
    amsmatch.unassign_ams(conn, sid)
    got = conn.execute("SELECT sl.id, sl.cabinet, sl.row, sl.pos FROM spools s JOIN slots sl ON sl.id = s.slot_id WHERE s.id = ?", (sid,)).fetchone()
ok("it is back in its own place", got and tuple(got)[1:] == where, (old, where, got and tuple(got)))
done()
