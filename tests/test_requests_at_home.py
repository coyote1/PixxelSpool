"""Every request of the interface that changes something, sent as a browser at home sends it. Over plain http no browser says that a
request comes from the page itself (Sec-Fetch-Site is only for https and localhost), so access.same_origin_only goes by the content
type: a request without one is turned down there, and nobody notices while testing at 127.0.0.1. The senders are read from the source,
a new one is checked without being entered here."""
import re

from starlette.responses import JSONResponse
from starlette.routing import Route

from helper import ROOT, Client, begin, done, ok
from filament_tool.api import access
from filament_tool.web import App

begin()
STATIC = ROOT / "filament_tool" / "static"
FILES = sorted(p for p in STATIC.rglob("*") if p.suffix in (".js", ".html"))
SENDER = re.compile(r"(?<![\w.$])(?:window\.)?(fetch|api)\(|\.(sendBeacon)\(|\.(open)\(\s*[\"'`](?=[A-Z]+[\"'`])")
GOES_ON = re.compile(r"\.setRequestHeader\(\s*[\"']Content-Type[\"']\s*,\s*[\"']([^\"']+)[\"']", re.I)
HEADER = re.compile(r"[\"']?content-type[\"']?\s*:\s*(?:[\"']([^\"']+)[\"']|([\w.]+))", re.I)
BLOB = re.compile(r"\btype:\s*[\"']([\w.+-]+/[\w.+-]+)[\"']")


def call(src: str, at: int) -> str:
    """The text of a call from its opening bracket to the closing one (brackets in texts do not count)."""
    depth, quote, i = 0, "", at
    while i < len(src):
        c = src[i]
        if quote:
            if c == "\\":
                i += 1
            elif c == quote:
                quote = ""
        elif c in "\"'`":
            quote = c
        elif src.startswith("//", i):
            i = src.find("\n", i)
        elif src.startswith("/*", i):
            i = src.find("*/", i) + 1
        elif c in "([{":
            depth += 1
        elif c in ")]}":
            depth -= 1
            if not depth:
                return src[at:i + 1]
        i += 1
    return src[at:]


def named(text: str) -> str:
    """The content type a call names, the header before the one of its Blob."""
    m = HEADER.search(text) or BLOB.search(text)
    return next(g for g in m.groups() if g) if m else ""


def senders(src: str) -> list:
    """(line, kind, method, content type, address) of everything that sends a change. The type is "" when none is named:
    then it is up to the browser, and that is what a foreign page can send as well."""
    out = []
    for m in SENDER.finditer(src):
        kind, at = next(k for k in m.groups() if k), src.index("(", m.start())
        text, line = call(src, at), src.count("\n", 0, at) + 1
        if re.search(r"(function|async)\s+$", src[max(0, m.start() - 12):m.start()]):
            continue                    # the function api() itself: its fetch() is found as well
        method = re.search(r"method:\s*[\"'](\w+)[\"']", text)
        address = re.match(r"\(\s*(?:[\"']\w+[\"']\s*,\s*)?[\"'`]([^\"'`]*)", text)
        if kind == "open":              # XMLHttpRequest: its type follows in a line of its own
            verb, more = re.match(r"\(\s*.(\w+)", text)[1], GOES_ON.search(src, at, at + 400)
            ctype = more[1] if more else ""
        elif kind == "sendBeacon":
            verb, ctype = "POST", named(text)
        else:
            if not method and not (kind == "fetch" and "...opts" in text) and not re.search(r"\bmethod\b", text):
                continue                # only reads
            if kind == "api" and "headers" not in text:
                continue                # as api() sends it
            verb, ctype = method[1] if method else "POST", named(text)
        if verb not in ("GET", "HEAD"):
            out.append((line, kind, verb, ctype, address[1] if address else ""))
    return out


ok("without a type is found", [s[2:4] for s in senders('navigator.sendBeacon("api/x"); fetch("api/y", { method: "POST", body: b })')] == [("POST", ""), ("POST", "")])
ok("a type further on is another call's", senders('fetch("a", { method: "POST" }); fetch("b", { method: "PUT", headers: { "Content-Type": "text/csv" } })')[0][3] == "")

app = App()                             # only the checks in front of the app: nothing is changed, restarted or switched off
access.install(app)


async def arrived(_request):
    return JSONResponse({"arrived": True})
app.router.routes.append(Route("/{path:path}", arrived, methods=["GET", "POST", "PUT", "PATCH", "DELETE"]))


UA = {"user-agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 Version/18.0 Safari/604.1"}
WAYS = {"http at home": {**UA, "host": "192.168.1.20:8000", "origin": "http://192.168.1.20:8000"},
        "http, .local": {**UA, "host": "pixxelspool.local", "origin": "http://pixxelspool.local", "referer": "http://pixxelspool.local/"},
        "https proxy": {**UA, "host": "127.0.0.1:8000", "origin": "https://pi.tail1.ts.net", "sec-fetch-site": "same-origin", "x-forwarded-proto": "https"},
        "sidebar, http": {**UA, "host": "172.30.33.5:8000", "origin": "http://homeassistant.local:8123", "x-ingress-path": "/api/hassio_ingress/abc"}}
FOREIGN = {"foreign page": {"origin": "https://evil.example", "sec-fetch-site": "cross-site"}, "another port": {"origin": "https://pi.lan:81", "sec-fetch-site": "same-site"},
           "hidden origin": {"origin": "null"}}
c, found = Client(app), 0
for f in FILES:
    src = f.read_text(encoding="utf-8")
    name = str(f.relative_to(STATIC))
    for line, kind, verb, ctype, address in senders(src):
        found += 1
        if re.fullmatch(r"[\w.]+", ctype):
            ctype = "image/png"         # the type of the picture that was chosen
        path = "/" + re.sub(r"\$\{.*?\}", "1", address).split("?")[0].lstrip("/") if address.startswith("api/") else "/api/linktag/cancel"
        send = lambda h: c.request(verb, path, headers={**h, "content-type": ctype}, data=b"x")
        got = {w: a.status_code for w, h in WAYS.items() if not (a := send(h)).json().get("arrived")}
        ok(f"{name}:{line} {verb} {path} arrives", not got, (ctype or "no content type", got))
        got = {w: a.status_code for w, h in FOREIGN.items() if (a := send({**UA, **h})).status_code != 403}
        ok(f"{name}:{line} not from elsewhere", not got, got)
    # what a page can send without a script's say in the type, and an address that leaves the folder PixxelSpool is served in (Home Assistant's sidebar)
    ok(f"{name}: no form, ping or request of another kind", not (bad := re.findall(r"<form[^>]*\b(?:method|action)=|\bping=|\.submit\(|\bnew Request\(", src)), bad)
    ok(f"{name}: addresses stay in the folder", not (bad := re.findall(r"(?:\bfetch|\bapi|\bEventSource|sendBeacon|register)\(\s*[\"'`]/[^\"'`]*|(?:src|href)=\\?[\"']/[^\"']*", src)), bad)
ok("the senders were found", found >= 15, found)

done()
