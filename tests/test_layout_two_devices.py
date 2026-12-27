"""Changes to the storages that are not applied yet while another device changes them too: what was changed here is kept, everything else is
taken as it is saved now. Runs that part of storageedit.js (node, or what macOS brings along)."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"
text = (JS / "storageedit.js").read_text()
ok("the merge is there", "const cabWas = " in text and "layoutFollow(st.cabinets" in (JS / "backup.js").read_text())
part = text[text.index("const cabWas = "):text.index("// beta.18: every reserve is an entry")] if "const cabWas = " in text else ""
CODE = """
var out = {}, cabDraft = null, resDraft = null, drawn = 0, drawCabEditor = () => { drawn++; }, SET = () => saved, saved = {};
%s
var cab = (key, o) => ({ key, code: key, name: key, unit: "level", rows: 3, per_row: 6, levels: [], slot_opts: {}, dry: false, mats: [], depth: 1, lower_from: 0, ...o });
var A = cab("A"), B = cab("B"), run = (was, mine, now) => layoutMerge(layCopy(was), mine, now).map((c) => [c.key, c.name, c.rows, c.per_row, c.levels.join("+"), c.dry].join(" "));
out.untouched = run([A, B], [A, { ...B, dry: true }], [cab("A", { name: "new", rows: 5 }), B]);
out.fields = run([A, B], [{ ...A, dry: true }, B], [cab("A", { name: "new" }), B]);
out.shape = run([A, B], [{ ...A, rows: 2 }, B], [cab("A", { name: "new", per_row: 7, levels: [7, 7, 5] }), B]);
out.shape2 = run([A, B], [{ ...A, name: "mine" }, B], [cab("A", { per_row: 7, levels: [7, 7, 5] }), B]);
out.both = run([A, B], [{ ...A, name: "mine" }, B], [cab("A", { name: "theirs" }), B]);
out.added = run([A, B], [A, B, cab("", { name: "here" })], [A, B, cab("C")]);
out.gone = run([A, B], [{ ...A, dry: true }], [A, cab("B", { name: "new" })]);
out.goneThere = run([A, B], [{ ...A, dry: true }, B], [A]);
out.goneThere2 = run([A, B], [A, { ...B, dry: true }], [A]);
// from the copy to applying: only what has a copy, the reserves with it
saved = { reserves: [{ key: "U1", code: "Z", name: "R", areas: 1 }] };
var r = resEdits(); r[0].areas = 4; resDraft = r;
var body = layoutFollow([A, B], [{ key: "U1", code: "Z", name: "theirs", areas: 1 }, { key: "U2", code: "K", name: "Box", areas: 1 }]);
out.reserves = body.reserves.map((x) => x.name + x.areas); out.cabs = body.cabinets.length; out.drawn = drawn;
layoutFollow([A, B], cabWas.res); out.again = drawn;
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
    file = f"{DATA}/layout.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", got.get("end") == "yes", got or r.stderr)
    plain = "B B 3 6  false"
    for name, key, want in (
            ("a storage not touched here is as the other device left it", "untouched", ["A new 5 6  false", "B B 3 6  true"]),
            ("one storage, two fields: both changes count", "fields", ["A new 3 6  true", plain]),
            ("levels and slots go together: those of here", "shape", ["A new 2 6  false", plain]),
            ("or those of the other device", "shape2", ["A mine 3 7 7+7+5 false", plain]),
            ("the same field twice: the one applied last", "both", ["A mine 3 6  false", plain]),
            ("added here and there: both", "added", ["A A 3 6  false", plain, " here 3 6  false", "C C 3 6  false"]),
            ("deleted here stays deleted", "gone", ["A A 3 6  true"]),
            ("deleted there: gone here too", "goneThere", ["A A 3 6  true"]),
            ("unless it was changed here", "goneThere2", ["A A 3 6  false", "B B 3 6  true"]),
            ("the reserves the same way", "reserves", ["theirs4", "Box1"]),
            ("storages without a copy: as saved", "cabs", 2), ("the editor shows the result", "drawn", 1), ("once", "again", 1)):
        ok(name, got.get(key) == want, got.get(key))
done()
