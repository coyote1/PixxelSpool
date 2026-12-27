"""Windows that keep what was entered: drying by hand with an impossible duration (or refused by the printer) and the invoice in another
currency with an amount far too big used to close, and everything had to be entered again. And one set of names for the sounds."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"
ams, prices, news = ((JS / f"{n}.js").read_text(encoding="utf-8") for n in ("ams", "prices", "news"))
cut = lambda s, a, b: s[s.index(a):s.index(b, s.index(a))]
node = shutil.which("node")
if node or sys.platform == "darwin":
    code = r"""
var out = {}, opts = null, said = [], sent = [], refuse = false, focused = 0;
var L = (t) => t, tr = (t) => t, esc = (t) => t, toast = (t) => { said.push(t); }, inT = (v) => v, outT = (v) => +v, TSYM = () => "C", fmtT = (v) => v, fmtMin = (v) => v;
var ceStep = () => "", ceSteppers = () => {}, unitOf = () => "AMS 1", isExt = () => false, moneyIn = () => "", CUR = () => "EUR", priceStr = (v) => v;
var overview = { ams: [{ printer: "p1", entity: "ams:0", type: "PLA" }] }, printerData = { printers: [{ id: "p1", ctl: { dry: { PLA: [45, 45, 8, 8] } } }] };
var ctl = (pid, act, b) => { sent.push(b.hours); return refuse ? Promise.reject(new Error("The printer refused")) : Promise.resolve({}); };
var fields = {}, field = (k) => (fields[k] ??= { value: k === "[data-drymat]" ? "PLA" : k === "[data-drytemp]" ? "45" : "8", focus() { focused++; } });
var win = { querySelector: field, querySelectorAll: () => [] }, document = { querySelectorAll: () => [win] };
var amount = { value: "", focus() {} }, find = () => amount;      // ($ means something else to osascript)
var ask = (t, o) => { opts = o; return new Promise(() => {}); };
""" + cut(prices, "function plainNum", "// a few number and date fields") + cut(prices, "async function invForeign", "// a PDF that is no invoice").replace("$(", "find(") \
        + cut(ams, "async function dryDialog", "// the printer's control") + r"""
var tell = async () => {
  invForeign({ amount: 36, currency: "CHF" });
  for (const v of ["", "abc", "-5", "0", "99999999999", "38,40"]) { amount.value = v; out["pay " + v] = !!(await opts.before()); }
  opts = null; dryDialog("p1|AMS 1"); const start = opts.before || (() => "closes");
  for (const h of ["", "-3", "999", "0", "6"]) { field("[data-dryhours]").value = h; out["dry " + h] = await start(); }
  refuse = true; out["dry refused"] = await start(); out.sent = sent; out.focused = focused; out.said = said;
};
"""
    file = f"{DATA}/keep.js"
    end = "tell().then(() => console.log(JSON.stringify(out)));" if node else """
tell().catch((e) => { out.err = String(e); }); function run() { return JSON.stringify(out); }"""
    open(file, "w", encoding="utf-8").write(code + end)
    r = subprocess.run([node, file] if node else ["/usr/bin/osascript", "-l", "JavaScript", file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout.strip() or "{}")
    for k, w in {"pay ": False, "pay abc": False, "pay -5": False, "pay 0": False, "pay 99999999999": False, "pay 38,40": True,
                 "dry ": False, "dry -3": False, "dry 999": False, "dry 0": False, "dry 6": True, "dry refused": False, "sent": [6, 6]}.items():
        ok(k, got.get(k) == w, got or r.stderr[:300])
page = (ROOT / "filament_tool" / "static" / "index.html").read_text(encoding="utf-8")
tries = dict(re.findall(r'data-try="(\w+)">([^<]+)<', page))
names = dict(re.findall(r'(\w+): L\("([^"]+)"\)', re.search(r"const npBarName = .*", news).group(0)))
ok("the sounds have one name each", tries == names and len(tries) == 6, (tries, names))
# the amounts of a print: a slip like "-5" is said, before rows without an amount are left out (none left: all amounts of the print gone)
prints = (JS / "prints.js").read_text(encoding="utf-8")
save = cut(prints, 'if (e.target.closest("[data-usave]"))', "api(`api/prints/")
ok("amounts of a print: impossible ones are said first", 0 < save.find("validity.badInput || +i.value < 0") < save.find("r.grams > 0"), save[:300])
done()
