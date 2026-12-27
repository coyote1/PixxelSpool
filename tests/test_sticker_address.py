"""The link PixxelSpool writes on a sticker by itself leads to PixxelSpool, whatever address the reader's call names: the links written
later go to the address of the last one."""
import asyncio

from starlette.requests import Request

from helper import Client, begin, done, new_spool, ok
from filament_tool import auth, db, stickers, wireless_reader
from filament_tool.api import access, pages
from filament_tool.main import app

begin()
c = Client(app, "192.168.1.50")
stickers.host.lan_ip = lambda: "192.0.2.7"
stickers.port = 8000


def reader(name):
    return {"authorization": "Bearer " + wireless_reader.pair(wireless_reader.new_code()["code"], name, "9.9.9-esphome", "T", name)["token"]}


one, two = reader("one"), reader("two")
A, B = "04AA0000000001", "04AA0000000002"
a, b = new_spool(), new_spool()
auth.set_password("test-pw-1")


def fresh():
    stickers._jobs.clear()
    stickers._order.clear()
    with db.session(write=True) as x:
        x.execute("DELETE FROM stickers")
        x.execute("UPDATE spools SET tray_uid = ? WHERE id = ?", ("NFC-" + A, a))
        x.execute("UPDATE spools SET tray_uid = ? WHERE id = ?", ("NFC-" + B, b))


def link(uid, who, host, written=False, **h):
    r = c.post("/api/wreader/scan", json={"uid": uid}, headers={**who, "host": host, **h})
    w = bytes.fromhex(r.json().get("write", ""))
    if w and written:
        c.post("/api/wreader/scan", json={"uid": uid, "written": "ok"}, headers={**who, "host": host})
    return {3: "http://", 4: "https://"}.get(w[6], "") + w[7:w.index(b"\xfe")].decode() if w else ""


for bad in ("evil.example", "evil.example:8000", "8.8.8.8", "[2606:4700::1]:80", "evil.example#.local", "evil.example/x.local", "192.168.1.5@evil.example"):
    fresh()
    ok(f"nothing written for {bad}", link(A, one, bad, True) == "")
    ok(f"and the next one is right after {bad}", link(B, two, "192.168.1.5:8000") == f"http://192.168.1.5:8000/#spool={b}")
for good in ("192.168.1.5:8000", "100.100.1.2:8000", "[fd00::1]:8000", "pixxelspool.local:8000", "pixxelspool"):
    fresh()
    ok(f"written for {good}", (got := link(A, one, good)) == f"http://{good}/#spool={a}", got)
fresh()
ok("only http and https", link(A, one, "192.168.1.5", **{"x-forwarded-proto": "javascript:alert(1)//"}) == f"http://192.168.1.5/#spool={a}")

# reached by a name of one's own (a proxy with an app password): as soon as a page was opened there
fresh()
ok("not known yet", link(A, one, "spool.example.org") == "")
asyncio.run(pages.events(Request({"type": "http", "method": "GET", "path": "/api/events", "query_string": b"", "client": ("192.168.1.50", 5),
                                  "headers": [(b"host", b"spool.example.org")]})))
ok("known", link(A, one, "spool.example.org", True, **{"x-forwarded-proto": "https"}) == f"https://spool.example.org/#spool={a}")
access.page_names.clear()
ok("after a restart as written before", link(B, one, "spool.example.org") == f"https://spool.example.org/#spool={b}")
done()
