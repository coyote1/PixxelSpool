"""New readers, scales and clocks: looked for only while a page is open, only those that belong to nobody, closed ones stay
closed, foreign names are cut down, only for whoever may set devices up, and nothing is sent on a test server.

The home network is played on 127.0.0.1: a small server answers the questions, the pages of the devices are made up."""
import json
import re
import socket
import struct
import threading
import time

from helper import ROOT, Client, begin, done, ok

from filament_tool import auth, db, findreader, halink, host, live, newdevices, settings, wireless_reader

begin()
READER, SCALE, OTHER, OURS, CLOCK = "pixxelspool-reader-a1b2c3", "pixxelscale-d4e5f6", "pixxelspool-reader-0f0f0f", "pixxelspool-reader-777777", "Kitchen"
NOT = "Not paired: enter the PixxelSpool address, then the pairing code"


# ------------------------------------------------------------ the packets of the devices
def label(name: str) -> bytes:
    return b"".join(bytes([len(p.encode())]) + p.encode() for p in name.split(".")) + b"\0"


def says(name: str, ip: str, service: str = findreader.SERVICE, /, **txt) -> bytes:
    body = b"".join(bytes([len(x)]) + x for x in (f"{k}={v}".encode() for k, v in txt.items()))
    one = lambda n, kind, data: n + struct.pack(">HHIH", kind, 1, 120, len(data)) + data
    head = label(name.replace(".", "")).rstrip(b"\0") + label(service)
    return struct.pack(">6H", 0, 0x8400, 0, 2, 0, 0) + one(head, 16, body) + one(label(name.replace(".", "") + ".local"), 1, socket.inet_aton(ip))


def reader(name: str, ip: str, title: str = "") -> bytes:
    return says(name, ip, project_name=findreader.PROJECT, project_version="0.5.7", friendly_name=title or f"PixxelSpool Reader {name[-6:]}")


def starts(name: str, service: str = findreader.SERVICE) -> bytes:
    return struct.pack(">6H", 0, 0, 1, 0, 0, 0) + label(name + "." + service) + struct.pack(">2H", 255, 0x8001)


# ------------------------------------------------------------ the network: who is switched on, and what its page says
net, pages, asked, posts = {}, {}, [], []
box = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
box.bind(("127.0.0.1", 0))


def play() -> None:
    while True:
        data, who = box.recvfrom(9000)
        asked.append(data)
        if b"_esphomelib" in data:
            for p in list(net.values()):
                box.sendto(p, who)


threading.Thread(target=play, daemon=True).start()


def page(ip, path, post=False, timeout=4):
    if post:
        posts.append((ip, path))
    if ip not in pages:
        raise OSError("nobody there")
    if path.startswith("/api/v1/apps"):
        return pages[ip]
    return json.dumps({"state": pages[ip]})


findreader.GROUP, findreader._call, host.lan_ip = box.getsockname(), page, lambda: "127.0.0.1"
newdevices._ear = lambda: None
newdevices.CALM, newdevices.QUICK, newdevices.LISTEN, newdevices.PAGE_S = 0.4, 0.2, 0.12, 1.2
newdevices.AGAIN = 0.1
news = []
newdevices.broadcast = news.append


def wait(what, seconds: float = 6) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if what():
            return True
        time.sleep(0.03)
    return False


def names() -> list:
    return [d["name"] for d in newdevices.view()]


def stay(seconds: float) -> None:
    """A page stays open for so long."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        newdevices.watch()
        time.sleep(0.1)


def closed() -> None:
    newdevices._open = 0
    wait(lambda: not newdevices._thread or not newdevices._thread.is_alive())


from filament_tool.main import app
newdevices.broadcast = news.append
web = Client(app)

# ------------------------------------------------------------ a test server sends nothing
net[READER], pages["192.168.77.10"] = reader(READER, "192.168.77.10"), NOT
ok("it is a test server", newdevices.MOCK)
ok("no device on a test server", web.post("/api/wreader/new", json={"quick": True}).json() == {"devices": []})
time.sleep(0.5)
ok("nothing sent, no search", not asked and newdevices._thread is None, asked)
newdevices.MOCK = False

# ------------------------------------------------------------ only while a page is open
time.sleep(0.5)
ok("no page, no question", not asked)
newdevices.watch()
ok("found while a page is open", wait(lambda: names() == [READER]), newdevices.view())
d = newdevices.view()[0]
ok("what the page gets", d == {"name": READER, "kind": "reader", "title": "PixxelSpool Reader a1b2c3", "ip": "192.168.77.10", "card": True}, d)
ok("told as an event, once", [n["devices"] for n in news] == [[d]], news)
ok("the search ends with the page", wait(lambda: not newdevices._thread.is_alive()))
n = len(asked)
time.sleep(0.9)
ok("then it is silent", len(asked) == n)
asked.clear()
stay(2.0)
ok("in a calm rhythm: one question for readers, one for clocks", 4 <= len(asked) <= 12, len(asked))
ok("nothing was written to a device", not posts, posts)

# switched off in the options
settings.save({"find_new": False})
closed()
asked.clear()
ok("switched off: nothing shown", newdevices.watch() == [])
time.sleep(0.4)
ok("switched off: nothing asked", not asked)
settings.save({"find_new": True})
ok("the option is kept", settings.load()["find_new"] is True and "find_new" in settings.SWITCHES)

# ------------------------------------------------------------ only those that belong to nobody
net[OTHER], pages["192.168.77.11"] = reader(OTHER, "192.168.77.11"), "Paired with PixxelSpool"
net["silent"] = reader("silent", "192.168.77.12")                              # does not say how it stands
net["far"], pages["8.8.8.8"] = reader("far", "8.8.8.8"), NOT                   # not in the home network
net["lamp"] = says("lamp", "192.168.77.13", project_name="somebody.lamp")
net[SCALE], pages["192.168.77.14"] = reader(SCALE, "192.168.77.14", "PixxelScale neo d4e5f6"), NOT
code = wireless_reader.new_code()["code"]
ours = wireless_reader.pair(code, dev=OURS)
net[OURS], pages["192.168.77.15"] = reader(OURS, "192.168.77.15"), "Paired, but PixxelSpool does not answer"
net[CLOCK], pages["192.168.77.16"] = says(CLOCK, "192.168.77.16", findreader.CLOCKS, id="a1b2c3", name="Kitchen"), '["time"]'
net["Used"], pages["192.168.77.17"] = says("Used", "192.168.77.17", findreader.CLOCKS, id="d4d4d4", name="Used"), '["time","pixxelspool-room"]'
stay(1.3)
ok("the unpaired ones, in the order they came", names()[0] == READER and set(names()) == {READER, SCALE, "awtrixng-a1b2c3"}, names())
ok("their kinds", {d["name"]: d["kind"] for d in newdevices.view()} == {READER: "reader", SCALE: "scale", "awtrixng-a1b2c3": "clock"})
wireless_reader._live[ours["id"]]["last_seen"] = 0
newdevices._later.clear()
stay(0.9)
ok("one of ours that lost its way is not new", OURS not in names(), names())
ok("the search by hand still offers it", any(d["name"] == OURS and not d["paired"] for d in findreader.find(0.4)))

# ------------------------------------------------------------ names from the network are foreign text
bad = "<img src=x onerror=alert(1)>\u202e\n" + "x" * 90
net["evil"], pages["192.168.77.18"] = reader("evil", "192.168.77.18", bad), NOT
net["<b>evil"], pages["192.168.77.19"] = reader("<b>evil", "192.168.77.19"), NOT
stay(1.0)
t = next((d["title"] for d in newdevices.view() if d["name"] == "evil"), "")
ok("cut to 40 characters, one line, nothing invisible", 0 < len(t) <= 40 and t.isprintable() and "\u202e" not in t, repr(t))
ok("a name that is none is left out", not any("<" in n for n in names()), names())
js = (ROOT / "filament_tool/static/js/paircard.js").read_text(encoding="utf-8")
ok("the page writes them as text only", not re.search(r"\$\{[^}]*\.(title|name|ip)\b", re.sub(r"\$\{esc\([^}]*\)\}", "", js)))
for n in ("evil", "<b>evil"):
    net.pop(n)
for i in range(60):
    net[f"many{i}"], pages[f"192.168.78.{i + 1}"] = reader(f"many{i}", f"192.168.78.{i + 1}"), NOT
stay(1.0)
ok("never more than a few", len(names()) <= newdevices.MAX_NEW, len(names()))
for i in range(60):
    net.pop(f"many{i}")
closed()
newdevices._new.clear()
newdevices._later.clear()

# ------------------------------------------------------------ closed: not by itself again
stay(0.9)
ok("both there again", {READER, SCALE} <= set(names()), names())
news.clear()
r = web.post("/api/wreader/new/close", json={"names": [READER, "unknown"]}).json()["devices"]
card = lambda n: next((d["card"] for d in newdevices.view() if d["name"] == n), None)
ok("closed, but still in the list", card(READER) is False and card(SCALE) is True, r)
ok("the other pages hear of it", news and not next(d["card"] for d in news[-1]["devices"] if d["name"] == READER))
ok("only what is there is remembered", list(wireless_reader.aside()) == [READER])
closed()
newdevices._new.clear()
newdevices._later.clear()
newdevices._starts(READER, "192.168.77.10")
stay(0.9)
ok("also after it was switched on again", card(READER) is False)
ok("kept in a file, for every device", "aside" in json.loads((db.DATA_DIR / "wireless_readers.json").read_text(encoding="utf-8")))
ok("nonsense is refused quietly", web.post("/api/wreader/new/close", json={"names": "x"}).status_code == 200)

# ------------------------------------------------------------ paired on one page: gone everywhere
news.clear()
real, findreader.pair = findreader.pair, lambda name, port="": {"id": "x", "name": "Reader 1", "kind": "reader"}
ok("paired", web.post("/api/wreader/find/pair", json={"name": READER}).json()["name"] == "Reader 1")
ok("it is gone, and forgotten that it was closed", READER not in names() and READER not in wireless_reader.aside() and news[-1]["devices"] != [])
findreader.pair = real
p = wireless_reader.pair(wireless_reader.new_code()["code"], dev=SCALE, hw="pixxelscale")
ok("paired by hand: gone as well", SCALE not in names(), names())
stay(0.8)
ok("and it stays away", SCALE not in names())

# ------------------------------------------------------------ two of them connected at the same moment, on two phones
keep = findreader._set, findreader._status, findreader._address
def takes_code(ip, what, value):
    slow, dev, hw = {"127.0.0.1": (0.9, "pixxelscale-two", "PixxelScale neo"), "127.0.0.2": (0.2, "pixxelspool-two", "PixxelReader")}[ip]
    def go():
        time.sleep(slow)
        try:
            wireless_reader.pair(value, hw=hw, dev=dev)
        except wireless_reader.PairError:
            pass
    if what == "Pairing code":
        threading.Thread(target=go).start()
findreader._set, findreader._status, findreader._address = takes_code, lambda ip: "", lambda ip: ""
def together(*who) -> list:
    out = [None] * len(who)
    for n, ip, kind in (("pixxelscale-two", "127.0.0.1", "scale"), ("pixxelspool-two", "127.0.0.2", "reader")):
        findreader._found[n] = {"name": n, "ip": ip, "title": n, "kind": kind, "at": time.time()}
    def one(i, n):
        try:
            out[i] = findreader.pair(n)
        except findreader.FindError as e:
            out[i] = {"error": str(e)}
    ts = [threading.Thread(target=one, args=(i, n)) for i, n in enumerate(who)]
    for t in ts:
        t.start(); time.sleep(0.05)
    for t in ts:
        t.join()
    return out
got = together("pixxelscale-two", "pixxelspool-two")
ids = {r.get("dev"): r["id"] for r in wireless_reader.entries()}
ok("each gets its own entry, none is said to be connected that is not", [x.get("id") for x in got] == [ids.get("pixxelscale-two", "-"), ids.get("pixxelspool-two", "-")]
   and [x.get("kind") for x in got] == ["scale", "reader"], (got, ids))
got = together("pixxelspool-two", "pixxelspool-two")
ok("the same one tapped on two phones: both say it is connected", got[0] == got[1] and "id" in got[0], got)
findreader._set, findreader._status, findreader._address = keep
for n in ("pixxelscale-two", "pixxelspool-two"):
    wireless_reader.remove(next(r["id"] for r in wireless_reader.entries() if r.get("dev") == n))

# ------------------------------------------------------------ removed here: new again only when it is switched on
pages["192.168.77.14"] = "Paired with PixxelSpool"
newdevices.START_S = 0.2
ok("removed", web.delete(f"/api/wreader/{p['id']}").status_code == 200)
stay(0.6)
pages["192.168.77.14"] = NOT        # with its next hello it noticed
stay(1.0)
ok("right after it only the list has it", card(SCALE) is False, newdevices.view())
closed()
newdevices._starts("lamp", "192.168.77.13")
ok("another device starts", card(SCALE) is False)
ear, out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM), socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
ear.bind(("127.0.0.1", 0))
newdevices._open = time.monotonic() + 60         # a page is open, but no search of its own runs (watch): it would find the scale first
out.sendto(starts(SCALE), ear.getsockname())
out.sendto(b"_esphomelib broken", ear.getsockname())
newdevices._later.clear()
newdevices._new.pop(SCALE)
out.sendto(net[SCALE], ear.getsockname())
heard = newdevices._hear(ear, 20)          # back with the first one
ok("a device that starts is heard", list(heard) == [SCALE], heard)
newdevices._look(heard, {}, None)
ok("switched on again: it introduces itself", card(SCALE) is True, newdevices.view())

wireless_reader.set_aside([SCALE], "removed", "192.168.77.14")
gone = net.pop(SCALE)
was = pages.pop("192.168.77.14")
stay(2.6)
net[SCALE], pages["192.168.77.14"] = gone, was
stay(1.0)
ok("switched off for a while: the same", card(SCALE) is True, (newdevices.view(), wireless_reader.aside()))

# just switched on, it notices only a moment later that it was removed
closed()
newdevices._new.clear()
newdevices._later.clear()
pages["192.168.77.14"] = "Paired with PixxelSpool"
newdevices._starts(SCALE, "192.168.77.14")
stay(0.8)
ok("still paired", SCALE not in names())
pages["192.168.77.14"] = NOT
stay(1.0)
ok("asked again soon", SCALE in names())
closed()

# ------------------------------------------------------------ rights
def events(headers: dict, seconds: float = 0.6) -> str:
    """What an open page or the integration hears in that time."""
    import asyncio
    got = []
    head = [(b"host", b"127.0.0.1:8000")] + [(k.encode(), v.encode()) for k, v in headers.items()]
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "GET", "scheme": "http", "path": "/api/events", "raw_path": b"/api/events",
             "query_string": b"", "root_path": "", "headers": head, "client": ("127.0.0.1", 5555), "server": ("127.0.0.1", 8000)}

    async def run():
        async def receive():
            await asyncio.sleep(3600)

        async def send(m):
            got.append(m.get("body", b"").decode() if m["type"] == "http.response.body" else str(m["status"]))
        live.loop = asyncio.get_running_loop()
        task = asyncio.create_task(app(scope, receive, send))
        await asyncio.sleep(seconds / 2)
        live.broadcast({"type": "newdevices", "devices": []})
        live.broadcast({"type": "changed"})
        await asyncio.sleep(seconds / 2)
        task.cancel()
        try:
            await task
        except (asyncio.CancelledError, Exception):
            pass
        live.loop = None
    asyncio.run(run())
    return "".join(got)


ok("an open page hears of new devices", '"newdevices"' in events({}))
key = halink.pair(halink.new_code()["code"], "Home Assistant")
token = key.get("token") or key.get("key")
h = {"authorization": f"Bearer {token}"}
said = events(h)
ok("the integration does not", '"changed"' in said and '"newdevices"' not in said, said)
auth.set_password("secret-1")
for path, body in (("/api/wreader/new", {}), ("/api/wreader/new/close", {"names": [SCALE]}), ("/api/wreader/find/pair", {"name": SCALE})):
    ok(f"{path} needs a sign-in", web.post(path, json=body).status_code == 401)
    ok(f"{path} is nothing for the integration", web.post(path, json=body, headers=h).status_code == 401)
web.cookies = {auth.COOKIE: auth.token()}
ok("signed in it works", web.post("/api/wreader/new", json={}).status_code == 200)
closed()
src = (ROOT / "filament_tool/static/js/readers.js").read_text(encoding="utf-8")
ok("the page closed at the reader step of the setup ends the test: scans count again on the other devices", 'addEventListener("pagehide"' in src and '"api/reader/test", new Blob([\'{"on":false}\']' in src)
ok("a weight that moved while calibrating: that is what it says", 'busy === "zero" || !c.steady' in src)
done()
