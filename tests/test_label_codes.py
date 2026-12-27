"""QR codes of the labels page (static/labels.html), run with its own functions: where they lead is switched while they are still
being fetched, and a code that did not come is fetched again."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
page = (ROOT / "filament_tool" / "static" / "labels.html").read_text(encoding="utf-8")
part = page[page.index("const QRTO = "):page.index("\nfunction sw(key")] + "\n" + re.search(r"^async function makeAll\(\) \{\n.*?^\}", page, re.M | re.S).group(0)
CODE = """
var out = {}, open = [], away = false, SLOTS = false, MODE = "spools", GEN = false, D = { addr: "", logo: true }, S = { qr: true, qrTo: "spool" };
var document = { body: { classList: { add() {}, remove() {} } } }, location = { href: "x" }, drawPages = () => {}, chosen = () => its;
var URLSearchParams = function (o) { return o; }, URL = function () { return this; };
var signedOut = false, T = (t) => t;
var fetch = (u) => away ? Promise.reject(new Error("away")) : signedOut ? Promise.resolve({ ok: true, redirected: true, json: async () => { throw new Error("HTML"); } }) : new Promise((yes) => open.push(() => { const q = u.search, got = {};
  String(q.ids).split(",").forEach((k) => (got[k] = `${q.addr || "ip"} ${q.target} ${k}`)); yes({ ok: true, json: async () => got }); }));
var rest = async () => { for (let i = 0; i < 30; i++) await null; }, all = async () => { for (let i = 0; i < 9; i++) { open.splice(0).forEach((f) => f()); await rest(); } };
// spool 2 has the color 7, and there is a spool 7
var its = [{ id: 2, pid: 7 }, { id: 7, pid: 9 }];
%s
(async () => {
  loadQrs(its); await rest(); S.qrTo = "color"; loadQrs(its); await all(); out.target = its.map(qrOf).join();
  S.qrTo = "spool"; out.before = its.map(qrOf).join();
  // more than one batch: the address changes between two of them
  its = Array.from({ length: 70 }, (_, i) => ({ id: 100 + i, pid: 1 }));
  loadQrs(its); await rest(); D.addr = "local"; loadQrs(its); await all(); out.local = [...new Set(its.map((x) => qrOf(x).split(" ")[0]))].join();
  D.addr = ""; out.ip = [...new Set(its.map((x) => qrOf(x).split(" ")[0]))].join();
  // the network is away once, then the labels are made again
  its = [{ id: 500, pid: 1 }]; S.qrTo = "spool"; away = true; out.told = await makeAll().then(() => "", (e) => e.message.slice(0, 28)); out.away = qrOf(its[0]); away = false; makeAll(); await rest(); await all(); out.again = qrOf(its[0]);
  // signed out meanwhile: the server leads to the page with the password
  its = [{ id: 600, pid: 1 }]; signedOut = true; out.out = await makeAll().then(() => "", (e) => e.message); signedOut = false;
  // a color without a shop page has no code, and that is all right
  its = [{ id: 700, pid: "" }]; S.qrTo = "shop"; out.none = await makeAll().then(() => "made", (e) => e.message);
  out.end = "yes";
})().catch((e) => (out.error = String(e)));
"""
code, node = CODE % part, shutil.which("node")
if node:
    run, text = [node], code + "\nsetTimeout(() => console.log(JSON.stringify(out)), 50);"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/codes.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", "end" in got, got or r.stderr)
    for name, key, want in (("“The color” chosen while codes load: every label has the code of its color", "target", "ip color 7,ip color 9"),
                            ("the codes of the spools stay theirs", "before", "ip spool 2,ip spool 7"),
                            ("another address chosen meanwhile", "local", "local"), ("the first address keeps its codes", "ip", "ip"),
                            ("no network: no code", "away", ""), ("and it is said instead of printing", "told", "PixxelSpool is not reachable"),
                            ("signed out meanwhile: said too", "out", "Please sign in first"), ("a color without a shop page: no reason to stop", "none", "made"), ("made again: the code is there", "again", "ip spool 500")):
        ok(name, got.get(key) == want, got or r.stderr)
done()
