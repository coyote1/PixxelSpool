"""The preview of a spool's page in the news (spooldemo.js): the real page with the real actions and an invented spool. Everything
on it works, the server is never asked for anything, and afterwards all is as it was (node, or what macOS brings along)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"


def function(file, name):
    m = re.search(rf"^(?:async )?function {name}\([^\n]*(?:\}}$|\n.*?^\}})|^const {name} = [^\n]*$", (JS / file).read_text(), re.M | re.S)
    return m.group(0) if m else ""


CODE = """
var window = {}, out = {}, asked = [], told = [], timers = [], every = [], spoolPage = null, panel = null, view = "storage", closed = 0, now = 1e12, stored = {}, answers = [];
var api = async (path, o) => { asked.push(((o || {}).method || "GET") + " " + path); return { seconds: 60, trays: [], spool: null }; };
var refresh = async () => { asked.push("refresh"); }, showSpool = (s) => { asked.push("card of " + s.id); }, spoolAsked = 0, overview = { slots: [], wreaders: { scales: ["mine"] } }, before = [api, refresh, showSpool];
var toast = (t, a) => { told.push(t); toast.run = a && a.run; }, tr = (t) => t, L = (t, ...a) => t.replace(/\\{(\\d)\\}/g, (_, i) => a[i]), T = (t) => t, esc = (t) => t, beep = () => {}, icon = () => "", isoDay = () => "2026-12-26";
var ask = async () => answers.shift() ?? true, askConfirm = ask, askEmpty = ask, SET = () => ({}), emptyHint = () => "", countsEmpty = () => 1, NOASK = "", slotById = () => null, restOf = (s) => ({ g: s.remain_pct * 10 });
var isExt = () => false, traySlot = (n) => n, cname = (s) => s.name_en, inTurn = () => () => true, drawSpoolPage = () => {}, pageRise = () => {};
var pref = (k, d) => stored[k] ?? d, setPref = (k, v) => { stored[k] = v; }, localStorage = { removeItem: (k) => { delete stored[k]; } };
var setTimeout = (f, ms) => timers.push(ms < 9000 ? f : null), clearTimeout = (t) => { if (t) timers[t - 1] = null; }, setInterval = (f) => every.push(f), clearInterval = (t) => { if (t) every[t - 1] = null; };
var part = () => ({ scrollTop: 0, remove() {}, append() {}, focus() {}, classList: { add() {}, remove() {} }, querySelector: (q) => q === ".spslot.wait" ? null : part() });
var pageShell = part, document = { body: part(), querySelector: () => null }, $ = part, after, winFrame = () => ({ box: part(), then(f) { after = f; }, close() { closed++; after(); } });
class Day extends Date { constructor(...a) { super(...(a.length ? a : [now])); } } Day.now = () => now; Date = Day;
%s
var ring = async () => { for (let i = 0; i < 4; i++) { const t = timers; timers = []; t.forEach((f) => f && f()); await rest(); } }, rest = async () => { for (let i = 0; i < 30; i++) await null; };
var settle = async (p) => { let over = false; const q = Promise.resolve(p).then((v) => { over = true; return v; }); for (let i = 0; i < 30 && !over; i++) { await rest(); if (!over) { const t = timers; timers = []; t.forEach((f) => f && f()); } } return q; };
var press = (act) => settle(pageClick({ target: { closest: (q) => q === "[data-pageact]" ? { dataset: { pageact: act } } : null } }));
var choose = (i) => { const t = spoolPage.data.trays[i]; return settle(pagePick({ dataset: { pageslot: t.entity, printer: t.printer } })); };
(async () => {
  stored.weighMode = "net"; openSpoolDemo(); const s = () => spoolPage.s;
  await press("ams"); await choose(2); out.waits = spoolPage.step; await ring(); out.put = spoolPage.step + " " + s().ams_slot;
  await press("undo"); out.undone = s().status + " " + s().ams_slot;
  await press("ams"); await choose(0); await press("stop"); await ring(); out.stopped = spoolPage.step + " " + s().ams_slot;
  await press("done"); const w = await settle(api("api/spools/demo/weigh", { method: "POST", body: { gross_g: 650 } })); out.weighed = w.rest_g + " " + w.pct + " " + w.spool.remain_pct;
  setPref("weighMode", "gross"); answers = ["8"]; await press("dryer"); out.dryer = !!s().dryer_until; now += 5e3; every.forEach((f) => f && f()); out.hours = Math.round(spoolPage.ahead / 36e5);
  now += 6e3; every.forEach((f) => f && f()); out.dry = s().dryer_until + " " + spoolPage.ahead + " " + told.pop();
  await press("empty"); out.empty = s().status; await settle(toast.run()); out.back = s().status + " " + s().slot_id;
  await press("empty"); await press("refill"); out.refill = [s().status, s().no, s().remain_pct].join();
  refresh(); showSpool({ id: 7 }); out.asked = asked.join("|"); asked = [];
  await press("ams"); await choose(1); closeSpoolPage(); await ring(); out.closed = closed + " " + spoolPage + " " + stored.weighMode; out.after = asked.join("|"); out.same = api === before[0] && refresh === before[1] && showSpool === before[2] && overview.wreaders.scales[0] === "mine";
  asked = []; spoolPage = { id: 7, s: { id: 7 }, el: part(), step: "spool" }; await press("ams"); out.real = asked[0];
  out.end = "yes";
})().catch((e) => (out.error = String(e) + e.stack));
"""
code = CODE % "\n".join([*(function("spoolpage.js", n) for n in ("pageMine", "closeSpoolPage", "pageStop", "pageStep", "pageLoad", "pageIn", "pagePick", "pageClick")),
                         "const askRefilled = ask;", function("spool.js", "spoolAction"), (JS / "spooldemo.js").read_text()])
node = shutil.which("node")
if node:
    run, text = [node], "const later = setTimeout;\n(() => {" + code + "\nlater(() => console.log(JSON.stringify(out)), 50); })();"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/example.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", got.get("end") == "yes", got or r.stderr)
    for name, key, want in (("nothing is asked of the server; the card of a real spool still opens", "asked", "card of 7"), ("a slot chosen: it waits for the spool", "waits", "wait"),
                            ("a moment later the spool is in", "put", "in AMS 1 · Slot 3"), ("undone: back in the storage", "undone", "stored null"),
                            ("stopped while waiting: nothing comes in", "stopped", "ams null"), ("weighed: without the empty spool", "weighed", "400 40 40"),
                            ("the dryer runs", "dryer", True), ("its hours pass in seconds", "hours", 3), ("and it is dry", "dry", "null 0 Drying finished: PLA Sky blue"),
                            ("marked as empty", "empty", "empty"), ("undone from the message", "back", "stored B-2-3"), ("a refill: a new spool, full", "refill", "stored,43,100"),
                            ("closed while waiting: it is gone, the choice in the scale window as before", "closed", "1 null net"),
                            ("what came meanwhile is fetched now", "after", "refresh"), ("the page works as before", "same", True), ("the real page asks the server", "real", "GET api/spools/7/ams")):
        ok(name, got.get(key) == want, got.get("error") or got or r.stderr)
done()
