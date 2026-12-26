"""On a slow line answers overtake each other: what was asked for last is shown. Runs the interface's own functions with a server
that answers in the order the test wants (node, or what macOS brings along)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"


def function(file, name):
    m = re.search(rf"^(?:async )?function {name}\([^\n]*(?:\}}$|\n.*?^\}})", (JS / file).read_text(), re.M | re.S)
    return m.group(0) if m else ""


CODE = """
var out = {}, open = [], view = "storage", shown = [], told = [], panel, spoolAsked = 0;
var api = (path) => new Promise((yes, no) => open.push({ path, yes, no }));
var toast = (t) => told.push(t), tr = (t) => t, esc = (t) => t, L = (t) => t, render = () => shown.push(panel.spool.id), revealPanel = () => {};
var LANG = "en", HOUR12 = () => false, box = { innerHTML: "" }, words = { value: "" }, logLvl = "";
var $ = (s) => s === "#logbox" ? box : words, document = { querySelectorAll: () => [] };
var overview = { ha: { climate: {}, room: { a: 1 } } }, SET = () => ({}), climData = null, climDays = 30, drawClimate = () => {};
%s
var rest = async () => { for (let i = 0; i < 20; i++) await null; };
(async () => {
  openSpool(1); openSpool(2); open[1].yes({ id: 2 }); await rest(); open[0].yes({ id: 1 }); await rest(); out.last = shown.join();
  open = []; shown = []; openSpool(3); view = "shop"; open[0].yes({ id: 3 }); await rest(); out.page = shown.join(); view = "storage";
  open = []; shown = []; openSpool(4); showSpool({ id: 9 }); open[0].yes({ id: 4 }); await rest(); out.scan = shown.join();
  open = []; shown = []; openSpool(6); panel = { kind: "new" }; open[0].yes({ id: 6 }); await rest(); out.fresh = shown.join();
  open = []; openSpool(5); open[0].no(new Error("away")); await rest(); out.told = told.join();
  open = []; loadClimate(); climDays = 1; loadClimate(); open[1].yes("day"); await rest(); open[0].yes("month"); await rest(); out.climate = climData;
  open = []; loadLogs(); words.value = "x"; loadLogs(); open[1].yes({ lines: [] }); await rest();
  open[0].yes({ lines: [{ ts: 1, level: "INFO", name: "old", msg: "old" }] }); await rest(); out.log = box.innerHTML.includes("old") ? "old" : "new";
})().catch((e) => (out.error = String(e)));
"""
src = "\n".join(function(*f) for f in (("news.js", "inTurn"), ("spool.js", "openSpool"), ("spool.js", "showSpool"), ("climate.js", "loadClimate"),
                                       ("access.js", "loadLogs")))
code, node = CODE % src, shutil.which("node")
if node:
    run, text = [node], code + "\nsetTimeout(() => console.log(JSON.stringify(out)), 50);"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/late.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", "log" in got, got or r.stderr)
    for name, key, want in (("two spools tapped: the last one opens", "last", "2"), ("no card over another page", "page", ""),
                            ("a scan is not covered by an older tap", "scan", "9"), ("nor a new spool on the reader", "fresh", ""), ("a tap that fails says why", "told", "away"),
                            ("climate: the range chosen last", "climate", "day"), ("log: the search typed last", "log", "new")):
        ok(name, got.get(key) == want, got or r.stderr)
done()
