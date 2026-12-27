"""A tap on a push opens what a click on the same entry in the bell opens: every link the app gives its notices, for every kind,
as Web Push and through Home Assistant. Runs the interface's own functions (node, or what macOS brings along)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
from filament_tool import hapush, host, push        # noqa: E402

APP = ROOT / "filament_tool"
JS = APP / "static" / "js"
# every link in the program: "opt:readertool", f"spool:{…}", "slot:" + …
fixed = {m for p in [*APP.glob("*.py"), *(APP / "api").glob("*.py")] for m in re.findall(r'"((?:opt|view):[a-z]+|(?:shop|dry|queue):)"', p.read_text())}
LINKS = sorted(fixed | {"spool:12", "slot:Ü/1 a", "order:7", "print:5:2026-12", "printer:p2"})
ok("the links of the program are found", {"opt:readertool", "opt:ordertool", "opt:backuptool", "opt:offsitetool", "opt:updatetool", "view:storage", "queue:", "dry:", "shop:"} <= set(LINKS), LINKS)
page = "".join(p.read_text() for p in (APP / "static").glob("*.html"))
ids = page + "".join(p.read_text() for p in JS.glob("*.js"))
ok("every place in the options is there", all(f'id="{x[4:]}"' in ids for x in LINKS if x.startswith("opt:")), [x for x in LINKS if x.startswith("opt:") and f'id="{x[4:]}"' not in ids])

web, ha = [], []
push._load = lambda: {"subs": [1], "kinds": push.KINDS, "known": push.KINDS}
push.ha_load = lambda: {"phones": ["mobile_app_a"], "origin": "http://192.0.2.9:8000"}


class Now:              # what goes out is only noted
    def __init__(self, target, args=(), **k):
        self.run = lambda: target(*args)

    def start(self):
        self.run()


push.threading = type("T", (), {"Thread": Now})
push.send = lambda title, body, url, *a: web.append(url)
hapush.send_later = lambda title, body, url, tag, urgency, **k: ha.append(hapush.message(title, body, url, tag, False, "http://192.0.2.9:8000")["data"]["url"])
seen = []
for kind in push.KINDS:
    for link in LINKS:
        push.notify(kind, "Text: {0}", ["x"], link=link, key="k:1")
        seen.append((kind, link))
ok("a push for each, both ways", len(web) == len(ha) == len(seen), (len(web), len(ha), len(seen)))
ok("the same through Home Assistant", all(b == "http://192.0.2.9:8000" + a for a, b in zip(web, ha)))
push.notify("printer", "Text", link="url:https://e.example", key="k:2")
ok("the page of somebody else: only from the bell", web.pop() == "/" and ha.pop())
host.HAAPP, host.ha_panel = True, lambda: "/app/pixxelspool"
ok("in Home Assistant's sidebar too", hapush._target("", web[0]) == "/app/pixxelspool" + web[0][1:], hapush._target("", web[0]))


def function(file, name):
    m = re.search(rf"^(?:async )?function {name}\([^\n]*(?:\}}$|\n.*?^\}})", (JS / file).read_text(), re.M | re.S)
    return m.group(0) if m else ""


bell = (JS / "bell.js").read_text()
click = re.search(r'body\.addEventListener\("click", (async \(e\) => \{.*?\n  \})\);', bell, re.S).group(1)
CODE = """
var out = { bell: [], push: [] }, log = [], linkWait = "", linkedSpool = async (id) => ({ id, ask: null }), lapSheet = null, printSheet = null, tabbarOn = () => true;
var did = (n) => (...a) => { log.push(n + ":" + a.map((x) => typeof x === "object" ? JSON.stringify(x) : String(x)).join()); };
var showView = did("view"), openOpt = did("opt"), showDryList = did("dry"), showQueue = did("queue"), shopGo = did("shop"), loadOrders = async () => {}, orderView = did("order");
var openSpool = did("spool"), openPrintSheet = (p) => did("print")(p.id), showSpool = did("shown"), highlight = did("slot"), openSpoolPage = did("page"), openColor = did("color"), showPrinter = did("printer");
var api = async () => [{ id: 5 }], toast = () => {}, L = (t, ...a) => t + a, tr = (t) => t, esc = (t) => t;
var overview = { slots: [{ id: "Ü/1 a", spools: [] }] }, takeHash = () => "", window = { open: did("window") }, $ = () => ({ classList: { remove() {} } });
var of = (e) => e.li, delNote = did("del"), clearBell = did("clear");
%s
var click = %s;
var rest = async () => { for (let i = 0; i < 30; i++) await null; };
(async () => {
  for (const [link, url] of %s) {
    log = []; await click({ li: { dataset: { link } }, target: { closest: () => null }, stopPropagation() {} }); await rest(); out.bell.push(log.join(" "));
    log = []; const h = url.slice(url.indexOf("#")); if (LINK_HASH.test(h)) await openSlotHash(h); await rest(); out.push.push(log.join(" "));
  }
  out.end = "yes";
})().catch((e) => (out.error = String(e)));
"""
pairs = sorted({(link, url) for (_, link), url in zip(seen, web)})
ok("one address per link, whatever the kind", len(pairs) == len(LINKS), pairs)
hashes = re.search(r"^const LINK_HASH = .*$", (JS / "status.js").read_text(), re.M).group(0).replace("const", "var", 1)
code = CODE % ("\n".join([hashes, function("bell.js", "openLink"), function("status.js", "openSlotHash")]), click, json.dumps(pairs))
node = shutil.which("node")
if node:
    run, text = [node], code + "\nsetTimeout(() => console.log(JSON.stringify(out)), 50);"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/opens.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", got.get("end") == "yes", got or r.stderr)
    for (link, url), a, b in zip(pairs, got.get("bell", []), got.get("push", [])):
        if link.startswith("spool:"):
            ok("a spool: its own page on the phone, as with its sticker", url == "/#spool=12" and "page:" in b, (url, a, b))
        else:
            ok(f"{link}: the push opens what the bell opens", a and a == b, (url, a, b))
strip = (JS / "strip.js").read_text()
ok("a message about one of several printers opens that one, not the one looked at last", "function showPrinter(ctl = false, id = pOpen)" in strip and "x.id === id" in function("strip.js", "showPrinter")
   and '"printer:" + pid' in (APP / "layernote.py").read_text() and '"printer:" + pid' in (APP / "watcher.py").read_text())
done()
