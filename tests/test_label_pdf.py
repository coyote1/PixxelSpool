"""The PDF of the labels page (static/labels.html) writes what the page shows, run with its own function: capital letters of the
storage name, "Black/White" without a space, two lines of a long name, a long word broken over two lines."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
page = (ROOT / "filament_tool" / "static" / "labels.html").read_text(encoding="utf-8")
CODE = """
var out = {};
// a line of the fake page takes 12 letters, each 10 wide and 20 high
var spanOf = (style, ...texts) => { let n = 0; const s = { style, childNodes: texts.map((data) => { const at = n; n += data.length; return { nodeType: 3, data, at }; }),
  closest: () => ({ getBoundingClientRect: () => ({ left: 0, top: 0 }) }) }; return s; };
var getComputedStyle = (s) => ({ fontStyle: "normal", fontWeight: "700", fontSize: "16px", fontFamily: "x", letterSpacing: "normal", textTransform: "none", ...s.style });
var document = { createRange: () => { let node, a, b; return { setStart: (n, i) => { node = n; a = n.at + i; }, setEnd: (n, i) => (b = n.at + i),
  getClientRects: () => { const got = []; for (let i = a; i < b; i = (Math.floor(i / 12) + 1) * 12) got.push({ left: i %% 12 * 10, top: Math.floor(i / 12) * 20,
    bottom: Math.floor(i / 12) * 20 + 20, height: 20, width: (Math.min(b, (Math.floor(i / 12) + 1) * 12) - i) * 10 }); return got; },
  getBoundingClientRect() { return this.getClientRects()[0]; } }; } };
%s
var lines = (...a) => { const got = [], no = () => {}; drawText({ save: no, restore: no, beginPath: no, rect: no, clip: no, fillText: (t, x, y) => got.push(`${t}@${x},${y}`) }, spanOf(...a), () => [0, 0, 1, 1], 1, 1); return got.join(" | "); };
out.caps = lines({ textTransform: "uppercase" }, "Lager links"); out.plain = lines({}, "Lager links");
out.slash = lines({}, "Black/", "White"); out.two = lines({}, "Dark Green  Matte Black"); 
out.broken = lines({}, "Sonnenblumengelb"); out.end = "yes";
"""
code, node = CODE % re.search(r"^function drawText\(.*?^\}", page, re.M | re.S).group(0), shutil.which("node")
if node:
    run, text = [node], code + "\nconsole.log(JSON.stringify(out));"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/pdf.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", "end" in got, got or r.stderr)
    for name, key, want in (("a storage name in capital letters", "caps", "LAGER LINKS@0,10"), ("other lines as they are", "plain", "Lager links@0,10"),
                            ("no space after the slash", "slash", "Black/White@0,10"), ("two lines", "two", "Dark Green@0,10 | Matte Black@0,30"),
                            ("a word broken over two lines", "broken", "Sonnenblumen-@0,10 | gelb@0,30")):
        ok(name, got.get(key) == want, got or r.stderr)
done()
