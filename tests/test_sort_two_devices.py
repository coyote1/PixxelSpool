"""Moving spools by hand while another device moves them too: planned swaps only go while both spools still lie where they were. Runs the
planning part of sorting.js (node, or what macOS brings along) and asks the server the same."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
from filament_tool import actions, db, logic

text = (ROOT / "filament_tool" / "static" / "js" / "sorting.js").read_text()
part = text[text.index("function sortApplyOp"):text.index("// the order PixxelSpool suggests")] + text[text.index("const sortMoved = "):text.index("function sortSummary")]
CODE = """
var out = {}, said = [], overview = null, SORT = { on: true, ops: [], start: new Map() }, L = (s) => s, Lp = (n, a, b) => (n === 1 ? a : b).replace("{0}", n), toast = (s) => said.push(s), drawSortBar = () => {}, tidyApplyLocal = () => { out.target = "yes"; };
%s
// three slots and the reserve; places: spool -> slot
var data = (places) => ({ slots: ["S1", "S2", "S3", "R"].map((id) => ({ id, kind: id === "R" ? "shelf" : "cabinet", spools: Object.keys(places).filter((k) => places[k] === id).map((k) => ({ id: +k, slot_id: id, product_id: +k })) })) });
var fresh = (places) => { said = []; overview = data(places); sortReplay(); return overview.slots.map((s) => s.id + ":" + s.spools.map((x) => x.id).sort().join("+")).join(" ") + " | " + SORT.ops.length + " " + sortMoved().length + " " + said.length; };
var plan = (...ops) => { SORT.ops = ops; ops.forEach((o) => { o.lead = ops[0]; }); }, swap = () => ({ kind: "swap", id: 1, other: 2, slot: "S2", from: "S1" }), move = (id, from, slot) => ({ kind: "move", id, other: null, slot, from });
var here = { 1: "S1", 2: "S2" };
plan(swap()); out.stays = fresh(here); out.again = fresh({ ...here, 3: "S3" });
plan(swap()); out.other = fresh({ 1: "S1", 2: "R" });
plan(swap()); out.own = fresh({ 1: "R", 2: "S2" });
plan(swap()); out.gone = fresh({ 2: "S2" });
plan(move(1, "S1", "S3")); out.taken = fresh({ 1: "S1", 2: "S3" });
plan(move(1, "S1", "R")); out.reserve = fresh({ 1: "S1", 2: "R" });
plan(); out.foreign = fresh({ 1: "S3", 2: "S2" });
plan(move(3, "S3", "R"), move(1, "R", "S1")); out.pair = fresh({ 1: "R", 3: "S2" });
SORT.target = {}; plan(); fresh(here);
out.end = "yes";
"""
code = CODE % part
node = shutil.which("node")
if node:
    run, text = [node], "{" + code + "\nconsole.log(JSON.stringify(out)); }"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps('var out = {}; try {' + code + '} catch (e) { out.error = e + " line " + e.line; }')}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/two.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", got.get("end") == "yes", got or r.stderr)
    for name, key, want in (
            ("nothing changed: the swap stays planned", "stays", "S1:2 S2:1 S3: R: | 1 2 0"),
            ("a spool elsewhere came: it stays planned and only its own moves count", "again", "S1:2 S2:1 S3:3 R: | 1 2 0"),
            ("the other one went to the reserve: the swap is dropped and said", "other", "S1:1 S2: S3: R:2 | 0 0 1"),
            ("the dragged one went to the reserve: dropped too", "own", "S1: S2:2 S3: R:1 | 0 0 1"),
            ("the dragged one is gone: dropped too", "gone", "S1: S2:2 S3: R: | 0 0 1"),
            ("the free slot was taken: the move is dropped", "taken", "S1:1 S2: S3:2 R: | 0 0 1"),
            ("the reserve takes several: the move stays", "reserve", "S1: S2: S3: R:1+2 | 1 1 0"),
            ("moved on another device only: that is no change of this one", "foreign", "S1: S2:2 S3:1 R: | 0 0 0"),
            ("two steps that belong together: not half of them", "pair", "S1: S2:3 S3: R:1 | 0 0 2"), ("the suggested order is left alone", "target", "yes")):
        ok(name, got.get(key) == want or key == "pair" and (got.get(key) or "").startswith(want[:-2]), got.get(key))

# the server: the same question once more when it is applied
with db.session(write=True) as conn:
    cab = [r["id"] for r in conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY id LIMIT 2")]
    shelf = conn.execute("SELECT id FROM slots WHERE kind != 'cabinet' LIMIT 1").fetchone()["id"]
    pids = [r["id"] for r in conn.execute("SELECT id FROM products ORDER BY id LIMIT 2")]
    a, b = (conn.execute("INSERT INTO spools (product_id, slot_id, in_cabinet, status) VALUES (?, ?, 1, 'stored')", (p, s)).lastrowid for p, s in zip(pids, cab))
where = lambda: [logic.get_spool(conn, x)["slot_id"] for x in (a, b)]
with db.session(write=True) as conn:
    actions.swap_spools(conn, a, b, at=cab)
    ok("both still there: swapped", where() == cab[::-1], where())
    conn.execute("UPDATE spools SET slot_id = ?, in_cabinet = 0 WHERE id = ?", (shelf, b))
    try:
        actions.swap_spools(conn, a, b, at=cab[::-1])
        ok("the other one lies in the reserve by now: refused", False)
    except logic.InventoryError as e:
        ok("the other one lies in the reserve by now: refused", "another device" in str(e), e)
    ok("and nothing moved", where() == [cab[1], shelf], where())
    actions.swap_spools(conn, a, b)
    ok("without the two places as before", where() == [shelf, cab[1]], where())
done()
