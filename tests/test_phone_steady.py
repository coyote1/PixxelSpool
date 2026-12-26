"""The phone in Safari: what must not jump, stay behind or be covered. Runs the parts of the page that decide it (node, or what macOS
brings along)."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
STATIC = ROOT / "filament_tool" / "static"


def part(file, first, last):
    s = (STATIC / file).read_text(encoding="utf-8")
    i = s.index(first)
    return s[i:s.index(last, i)]


def js(name, code):
    """what the code left in out; None where there is nothing to run it with"""
    node, file = shutil.which("node"), f"{DATA}/{name}.js"
    if node:
        run, text = [node], "var out = {};{" + code + "\nconsole.log(JSON.stringify(out)); }"
    elif sys.platform == "darwin":
        run = ["/usr/bin/osascript", "-l", "JavaScript"]
        text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps('var out = {}; try {' + code + '} catch (e) { out.error = e + " line " + e.line; }')}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
    else:
        return None
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout or "{}") or {"error": r.stderr}


# the card of a printer closes: the green frame around the slot in use goes at once, it does not stand on the page while the card shrinks
got = js("card", """
var set = new Set(["going"]), X = { turn: 1 }, S = { fly: { duration: 1 } }, later = () => {}, one = () => null;
var el = { card: { classList: { add: (c) => set.add(c), remove: (c) => set.delete(c), toggle: (c, on) => (on ? set.add(c) : set.delete(c)) } } };
""" + part("js/stripcard.js", "  const flight = ", "  X.stopAll = ") + """
flight(1, true); out.opens = set.has("going"); flight(1, false); out.closes = set.has("going");
""")
if got is not None:
    ok("closing, the frame leaves; opening, it comes", not got.get("opens") and got.get("closes"), got)

# the search in the bar at the top: Safari on the iPhone moved the page when it got the focus
got = js("search", """
var hear = {}, field = { addEventListener: (n, f) => (hear[n] = f), focus: (o) => { how = o; } }, how = null, stopped = 0, phone = true;
var $ = () => field, isIOS = () => phone, document = { activeElement: null }, e = { target: field, preventDefault: () => stopped++ };
""" + part("js/search.js", '$("#q").addEventListener("mousedown"', "// clearing the search") + """
hear.mousedown(e); out.still = stopped === 1 && how.preventScroll === true;
document.activeElement = field; hear.mousedown(e); out.caret = stopped === 1; document.activeElement = null; phone = false; hear.mousedown(e); out.others = stopped === 1;
""")
if got is not None:
    ok("the page stays where it is", got.get("still"), got)
    ok("a second tap places the cursor, other browsers do as before", got.get("caret") and got.get("others"), got)

# the bar with the printers shrinks while the page scrolls: justify-content has no way in between, the rings jumped by 28 px
rules = [r for r in (STATIC / "css" / "strip.css").read_text(encoding="utf-8").split("}") if "tabmin" in r and ".srprinter" in r]
ok("the rings glide to the middle", rules and not any("justify-content" in r for r in rules) and any("flex-grow: 1" in r for r in rules), rules)
done()
