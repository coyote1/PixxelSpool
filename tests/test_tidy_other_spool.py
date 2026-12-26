"""A tidy-up that is not finished (its plan is kept on the device, also over a reload) while the spools are others by now: storage reset or a
backup restored on another device. Numbers of spools are given out anew then; a new spool is not moved by the old plan. Runs that part
of tidy.js (node, or what macOS brings along)."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, Client, begin, done, ok

begin(update_check=False)
from filament_tool import main

web = Client(main.app)
spools = lambda: {s["id"]: s["created_at"] for sl in web.get("/api/overview").json()["slots"] for s in sl["spools"]}
one = web.post("/api/spools/manual", json={"product_id": 1}).json()["id"]
ok("the page knows since when a spool is there", bool(spools().get(one)), spools())
web.post("/api/reset", json={"confirm": "RESET"})
ok("after a reset the numbers start anew", web.post("/api/spools/manual", json={"product_id": 2}).json()["id"] == one)

JS = ROOT / "filament_tool" / "static" / "js"
text = (JS / "tidy.js").read_text()
ok("checked with every refresh", "tidyOther();" in (JS / "news.js").read_text() and "function tidyOther" in text)
part = text[text.index("// spools of the plan that are gone"):text.index("// done: the message, and for a run that took")] if "function tidyOther" in text else ""
part += "\n" + next(x for x in text.splitlines() if x.startswith("const tidySp = "))
CODE = """
var out = {}, saves = 0, TIDY = null, TIDY_OPEN = true, TIDY_LIST = false, here = [], tidySave = () => { saves++; }, tidyHeld = () => TIDY?.held || [], allSpools = () => here;
%s
var sp = (id, at) => ({ id, created_at: at }), st = (id) => ({ id, from: "A", to: "B", sp: tidySp(sp(id, "old")) });
var live = () => { TIDY = { steps: [st(1), st(2), st(3)], done: [0], held: [2, 3], orig: { 1: "A", 2: "A", 3: "A" } }; saves = 0; };
live(); here = [sp(1, "old"), sp(2, "old")]; tidyOther(); out.same = [TIDY.done.length, saves];
here = [sp(1, "old"), sp(2, "new"), sp(3, "old")]; tidyOther(); out.one = [TIDY.done.join(), TIDY.held.join(), Object.keys(TIDY.orig).join(), saves];
tidyOther(); out.once = saves;
live(); here = [sp(1, "new"), sp(2, "new"), sp(3, "new")]; tidyOther(); out.all = [TIDY, TIDY_OPEN, saves];
var fin = (id) => ({ id, to: "B", sp: tidySp(sp(id, "old")) });
TIDY = { mode: "empty", phase: "out", steps: [st(1), st(2)], done: [], fin: [fin(1), fin(2)], placed: [], orig: { 1: "A", 2: "A" } }; here = [sp(1, "new"), sp(2, "old")]; tidyOther(); out.fin = TIDY.fin.map((x) => x.id);
here = [sp(2, "new")]; tidyOther(); out.finAll = TIDY;
TIDY = { steps: [{ id: 1, sp: {} }], done: [] }; here = [sp(1, "new")]; tidyOther(); out.before = TIDY.done.length;
TIDY = null; tidyOther(); out.end = "yes";
"""
code = CODE % part
node = shutil.which("node")
if node:
    run, text = [node], "{" + code + "\nconsole.log(JSON.stringify(out)); }"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps('var out = {}; try {' + code + '} catch (e) { out.error = e + " line " + e.line; } out = { all: JSON.stringify(out) };')}); ObjC.deepUnwrap(c.evaluateScript("out").toDictionary).all"""
else:
    run = None
if run:
    file = f"{DATA}/tidy.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", got.get("end") == "yes", got or r.stderr)
    for name, key, want in (
            ("the same spools, one used up: the plan stays", "same", [1, 0]), ("one is another spool: only its steps go", "one", ["0,1", "3", "1,3", 1]),
            ("only once", "once", 1), ("all are others: the plan goes", "all", [None, False, 1]),
            ("emptied first: the other one is not taken out", "fin", [2]), ("none left: the plan goes", "finAll", None),
            ("a plan from before the update: as before", "before", 0)):
        ok(name, key in got and got[key] == want, got.get(key))
done()
