"""The preview of a spool's page in the news: the real page with an invented spool. Everything on it can be tried, and the server
is never asked for anything (node, or what macOS brings along)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
PAGE = (ROOT / "filament_tool" / "static" / "js" / "spoolpage.js").read_text()


def function(name):
    m = re.search(rf"^(?:async )?function {name}\([^\n]*(?:\}}$|\n.*?^\}})|^const {name} = [^\n]*$", PAGE, re.M | re.S)
    return m.group(0) if m else ""


CODE = """
var out = {}, asked = [], told = [], timers = [], spoolPage = null, closed = 0;
var api = async (path, o) => { asked.push(((o || {}).method || "GET") + " " + path); return { seconds: 60, trays: [], spool: null }; };
var spoolAction = async (s, a) => { asked.push(a); }, showSpool = () => asked.push("all details"), refresh = () => asked.push("refresh");
var toast = (t) => told.push(t), tr = (t) => t, L = (t) => t, beep = () => {}, isoDay = () => "2026-12-26", askConfirm = async () => true;
var isExt = () => false, traySlot = (n) => n, cname = (s) => s.name_en, inTurn = () => () => true, drawSpoolPage = () => {};
var setTimeout = (f, ms) => timers.push(ms < 9000 ? f : null), clearTimeout = (t) => { if (t) timers[t - 1] = null; }, ring = () => { const t = timers; timers = []; t.forEach((f) => f && f()); };
var part = () => ({ scrollTop: 0, remove() {}, append() {}, classList: { add() {}, remove() {} }, querySelector: (q) => q === ".spslot.wait" ? null : part() });
var pageShell = part, document = { body: part() }, winFrame = () => ({ box: part(), then() {}, close() { closed++; } });
%s
var rest = async () => { for (let i = 0; i < 40; i++) await null; };
var press = async (act) => { await pageClick({ target: { closest: (q) => q === "[data-pageact]" ? { dataset: { pageact: act } } : null } }); await rest(); };
var choose = async (i) => { const t = spoolPage.data.trays[i]; await pagePick({ disabled: false, dataset: { pageslot: t.entity, printer: t.printer, pageprinter: t.printer }, classList: part().classList }); await rest(); };
(async () => {
  openSpoolDemo(); const s = () => spoolPage.s;
  await press("ams"); await choose(2); out.waits = spoolPage.step; ring(); await rest(); out.put = spoolPage.step + " " + s().ams_slot;
  await press("undo"); out.undone = s().status + " " + s().ams_slot;
  await press("ams"); await choose(0); await press("stop"); ring(); await rest(); out.stopped = spoolPage.step + " " + s().ams_slot;
  await press("done"); await press("dryer"); out.dryer = !!s().dryer_until; await press("dryerstop"); await press("empty"); out.empty = s().status;
  await press("return"); await press("weigh"); await press("all"); out.told = told.join("|"); out.open = !!spoolPage;
  await press("ams"); await choose(1); closeSpoolPage(); ring(); await rest(); out.closed = closed + " " + spoolPage;
  out.asked = asked.join("|"); asked = [];
  spoolPage = { id: 7, s: { id: 7 }, el: part(), step: "spool" }; await press("ams"); await press("empty"); out.real = asked[0] + "|" + asked[1];
  out.end = "yes";
})().catch((e) => (out.error = String(e)));
"""
code = CODE % "\n".join(function(n) for n in ("pageMine", "closeSpoolPage", "pageStop", "pageStep", "pageLoad", "pageIn", "pagePick", "pageClick", "pageAsk", "openSpoolDemo", "pageOut",
                                              "pageFake", "pageTry"))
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
    for name, key, want in (("the example asks the server for nothing", "asked", ""), ("a slot chosen: it waits for the spool", "waits", "wait"),
                            ("a moment later the spool is in", "put", "in AMS 1 · Slot 3"), ("undone: back in the storage", "undone", "stored null"),
                            ("stopped while waiting: nothing comes in", "stopped", "ams null"), ("the dryer runs", "dryer", True), ("marked as empty", "empty", "empty"),
                            ("what leads out of the page says so", "told", "Undone|Only a preview.|Only a preview."), ("and it stays open", "open", True),
                            ("closed while waiting: it is gone", "closed", "1 null"), ("the real page still asks the server", "real", "GET api/spools/7/ams|empty")):
        ok(name, got.get(key) == want, got or r.stderr)
done()
