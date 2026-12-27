"""The page of a spool says "put it in now": the next AMS slot is for another spool by then, and the page no longer says so."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, Client, begin, done, ok
from filament_tool import main
from filament_tool.api import ams, machines

begin()
c = Client(main.app)
one, two = (c.post("/api/spools/manual", json={"product_id": i, "reserve": True}).json()["id"] for i in (1, 2))
events = []
ams.broadcast = lambda m: events.append(m["type"])
free = {"entity": "x", "printer": "t1", "name": "AMS 1 · Slot 2", "type": "Empty", "spool": None}
ams.view = lambda *a: [free]
put = lambda i: c.post(f"/api/spools/{i}/ams", json={"entity": "x", "printer": "t1"}).json()
ok("waits for it", put(one).get("seconds") and machines.waits_for(one) and not events, events)
ok("again: nobody is told", put(one).get("seconds") and not events, events)
ok("for another one now, the pages are told", put(two).get("seconds") and not machines.waits_for(one) and events == ["changed"], events)

src = (ROOT / "filament_tool" / "static" / "js" / "spoolpage.js").read_text(encoding="utf-8")
load = re.search(r"^async function pageLoad\(\) \{\n.*?^\}", src, re.M | re.S).group(0)
CODE = """
var out = {}, said = 0, steps = [], went = 0, next, spoolPage;
var L = (t) => t, toast = () => said++, api = async () => next, inTurn = () => () => true, drawSpoolPage = () => {};
var pageStep = (s) => { steps.push(s); spoolPage.step = s; }, pageIn = () => { went++; };
%s
var play = async (a, step = "wait") => { said = went = 0; steps = []; spoolPage = { id: 1, s: { id: 1, ams_slot: null }, step }; next = { trays: [], chip: false, waiting: 0, ...a, spool: { id: 1, status: "stored", ams_slot: null, ...a.spool } };
  await pageLoad(); return [spoolPage.step, said, went].join(); };
(async () => {
  out.on = await play({ waiting: 200 });
  out.other = await play({});
  out.chip = await play({ chip: true });
  out.arrived = await play({ spool: { ams_slot: "AMS 1 · Slot 2" } });
  out.late = await play({ spool: { ams_slot: "AMS 1 · Slot 2" } }, "ams");
  out.empty = await play({ waiting: 200, spool: { status: "empty" } });
  out.choosing = await play({}, "ams");
  out.end = true;
})();
""" % load
if node := shutil.which("node"):
    run, text = [node], CODE + "\nsetImmediate(() => console.log(JSON.stringify(out)));"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/page.js"
    open(file, "w", encoding="utf-8").write(text)
    p = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    r = json.loads(p.stdout or "{}")
    ok("the script ran to its end", r.get("end"), r or p.stderr)
    for name, key, want in (("still for this one: goes on waiting", "on", "wait,0,0"), ("for another one: back to the slots, said", "other", "ams,1,0"),
                            ("a Bambu spool: the AMS knows it by itself", "chip", "wait,0,0"), ("it is in", "arrived", "wait,0,1"),
                            ("it came in after all", "late", "ams,0,1"), ("used up meanwhile", "empty", "spool,0,0"), ("still choosing", "choosing", "ams,0,0")):
        ok(name, r.get(key) == want, r.get(key))
done()
