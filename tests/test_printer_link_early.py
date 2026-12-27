"""A tapped message about a printer opens the page: the printers may arrive after the storage. The link was gone by then and
nothing opened. Runs the interface's own function (node, or what macOS brings along)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
js = (ROOT / "filament_tool" / "static" / "js" / "strip.js").read_text()
CODE = """
var out = {}, log = [], printerData = null, pOpen = "p1", asked = 0, answer = null;
var loadPrinter = async () => { asked++; printerData = answer; }, printersShown = () => printerData?.printers || [], lanCtl = () => true, openCtl = (id) => log.push("ctl " + id);
var strip = { phone: () => true, openCard: (id, full) => log.push(id + " " + full) };
%s
(async () => {
  await showPrinter(false, "p3"); out.lost = [log.join(), asked];                                                                  // no answer: nothing, and no endless loop
  answer = { printers: ["p1", "p2", "p3"].map((id) => ({ id, connected: true, ctl: {} })) };
  await showPrinter(false, "p3"); out.early = [log.join(), asked]; log = [];
  showPrinter(false, "p2"); out.there = [log.join(), asked]; log = [];
  printerData = null; await showPrinter(true); out.ctl = [log.join(), asked];
  out.end = "yes";
})().catch((e) => (out.error = String(e)));
""" % re.search(r"^function showPrinter\(.*?^\}", js, re.M | re.S).group(0)
node = shutil.which("node")
if node:
    run, text = [node], CODE + "\nsetTimeout(() => console.log(JSON.stringify(out)), 50);"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/early.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", got.get("end") == "yes", got or r.stderr)
    ok("the printers do not come: nothing opens, asked once", got.get("lost") == ["", 1], got)
    ok("they come after the storage: the printer of the message opens", got.get("early") == ["p3 true", 2], got)
    ok("they are there: at once, not asked again", got.get("there") == ["p2 true", 2], got)
    ok("the control window, too", got.get("ctl") == ["p1 true,ctl p1", 3], got)
done()
