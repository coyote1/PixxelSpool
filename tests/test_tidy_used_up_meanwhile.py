"""Tidying up, the spools are out and are put back one by one: one marked as empty or deleted on another device meanwhile is not brought back
into the stock. Runs that part of tidy.js (node, or what macOS brings along)."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
text = (ROOT / "filament_tool" / "static" / "js" / "tidy.js").read_text()
put = text[text.index("async function tidyPut("):text.index("// a spool on the reader: the one shown before")]
extra = [x for x in text.splitlines() if x.startswith(("const tidyThere = ", "const tidyStayOut = "))]
CODE = """
var out = {}, calls = [], said = [], ended = 0, here = [{ id: 1 }, { id: 3 }], TIDY = null, allSpools = () => here, slotOf = (id) => (here.some((x) => x.id === id) ? { id: "R" } : undefined),
  api = (url) => { calls.push(url); return Promise.resolve({}); }, tidyMv = (id, slot_id) => ({ slot_id }), toast = (s) => said.push(s), tr = (s) => s, T = (k, x) => k + x, Lp = (n, a) => a.replace("{0}", n),
  tidyFinished = () => { ended++; }, tidySave = () => {};
%s
TIDY = { fin: [{ id: 1, to: "A" }, { id: 2, to: "B" }, { id: 3, to: "C" }], placed: [], focus: 2 };
var run = tidyPut(2).then(() => { out.gone = [calls.length, said.join(), TIDY.placed.join(), TIDY.focus]; return tidyPut(1); })
  .then(() => { out.there = [calls.join(), said[1], TIDY.placed.join(), ended]; return tidyPut(3); }).then(() => { out.last = ended; });
"""
code = CODE % ("\n".join(extra) + "\n" + put)
node = shutil.which("node")
if node:
    run, text = [node], "{" + code + "\nrun.then(() => console.log(JSON.stringify(out))); }"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/put.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("used up meanwhile: no move, said, off the list", got.get("gone") == [0, "1 spool was used up or removed meanwhile, it stays out.", "2", None], got or r.stderr)
    ok("one that is there: put on its slot", got.get("there") == ["api/spools/1/move", "movedToA", "2,1", 0], got)
    ok("the last one ends it", got.get("last") == 1, got)
src = (ROOT / "filament_tool" / "static" / "js" / "tidy.js").read_text()
ok("the same with all at once, one by one after an error", "moves.filter((x) => tidyThere(x.id))" in src)
done()
