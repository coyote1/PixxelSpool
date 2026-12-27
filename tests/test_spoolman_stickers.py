"""Spools imported from Spoolman a second time after a reset: their stickers get a link to the new number, not keep the old one."""
from helper import begin, done, ok
from filament_tool import db, reader, scanning, spoolman, stickers, wireless_reader
from filament_tool.api import readers

begin()
A, B = "04A1B2C3D4E5F6", "04112233445566"
R = {"id": "r1", "kind": "reader", "fw": "0.5.7-esphome"}
SPOOLS = [{"id": i, "filament": {"name": f"Color {i}", "material": "PLA", "weight": 1000, "vendor": {"name": "Maker"}}, "tags": [{"uid": u}]}
          for i, u in ((1, A), (2, B))]


class Request:
    headers = {"host": "192.0.2.9:8000"}
    client = None
    class url:
        scheme = "http"


readers._wreader_auth = lambda r: (R, None)
wireless_reader.seen = lambda r: None
wireless_reader.parse_scan = lambda p: reader.plain_tag(bytes.fromhex(p["uid"]))


def fill(*sids) -> dict:
    """Import these: {UID: number of the spool}"""
    with db.session(write=True) as c:
        spoolman.commit(c, spoolman.load(SPOOLS, "file"), {str(s): "custom" for s in sids})
        return {r["tray_uid"][4:]: r["id"] for r in c.execute("SELECT id, tray_uid FROM spools WHERE tray_uid IS NOT NULL")}


def place(uid):
    """On the reader: the link it is to write, None if there is one already."""
    stickers._jobs.clear()
    w = readers.wreader_scan(Request, {"uid": uid}).get("write")
    if w:
        readers.wreader_scan(Request, {"uid": uid, "written": "ok"})
    return w and bytes.fromhex(w)


link = lambda i: stickers.ndef(f"http://192.0.2.9:8000/#spool={i}")
was = fill(1, 2)
ok("imported: the sticker gets its link", place(B) == link(was[B]) and place(B) is None, was)
with db.session(write=True) as c:
    scanning.reset_storage(c)
now = fill(2)
ok("another number now", now[B] != was[B], (was, now))
with db.session() as c:
    ok("nothing known of the old link", stickers.link_of(c, B) == "", stickers.link_of(c, B))
got = place(B)
ok("written again", got == link(now[B]), got)

done()
