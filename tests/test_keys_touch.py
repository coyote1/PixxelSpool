"""The page with the keyboard only, for a finger and for weak eyes. Runs or reads the parts that decide it."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
STATIC = ROOT / "filament_tool" / "static"
css = {f.name: f.read_text(encoding="utf-8") for f in (STATIC / "css").glob("*.css")}
dlg = (STATIC / "js" / "dialogs.js").read_text(encoding="utf-8")


def js(name, code):
    """what the code left in out; None where there is nothing to run it with"""
    node, file = shutil.which("node"), f"{DATA}/{name}.js"
    if node:
        run, text = [node], "var out = {};" + code + "\nconsole.log(JSON.stringify(out));"
    elif sys.platform == "darwin":
        run, text = ["/usr/bin/osascript", "-l", "JavaScript"], "var out = {};" + code + "\nJSON.stringify(out);"
    else:
        return None
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=30)
    return json.loads(r.stdout) if r.stdout.strip() else {"error": r.stderr[-300:]}


# Enter held a little long, or pressed twice, on "Empty": the same press answered the question that came up, the spool was empty
i = dlg.index("function winOpen(")
got = js("winopen", """var now = 1000, keys = [], heard = 0, field = false;
  var performance = { now: () => now }, box = { querySelector: () => null, hasAttribute: () => true, focus() {} };
  var wrap = { isConnected: true, contains: () => true }, winTop = () => wrap, winField = () => field, winAside = () => false;
  var document = { activeElement: {}, querySelector: () => null, addEventListener: (n, f) => { if (n === "keydown") keys.push(f); }, removeEventListener() {} };
""" + dlg[i:dlg.index("\n}\n", i) + 3] + """
  winOpen(wrap, box, { focus: false, esc: () => {}, key: () => { heard++; } });
  var press = (key, at, repeat) => { now = 1000 + at; var was = heard, stop = 0; keys[0]({ key: key, repeat: !!repeat, target: {}, preventDefault: () => { stop = 1; }, stopPropagation() {} }); return [heard - was, stop]; };
  out.held = press("Enter", 500, true); out.held2 = press("Enter", 900, true);
  out.twice = press("Enter", 120); out.space = press(" ", 120);
  out.own = press("Enter", 900); out.ownheld = press("Enter", 1400, true);
  field = true; out.typed = press(" ", 100);""")
ok("the key that opened a window does not answer it", got is None or [got.get(k) for k in ("held", "held2", "twice", "space")] == [[0, 1]] * 4, got)
ok("a press of its own does, and a space can be typed at once", got is None or [got.get(k) for k in ("own", "ownheld", "typed")] == [[1, 0]] * 3, got)

# the last button of the window NFC readers: Tab went on to the page behind it, what is folded away there counted as a stop
i = dlg.index("function winStops(")
got = js("winstops", """var getComputedStyle = () => ({ visibility: "visible" });
  var el = (name, seen) => ({ name: name, tabIndex: 0, disabled: false, type: "", closest: () => null, getClientRects: () => [1], checkVisibility: () => seen });
""" + dlg[i:dlg.index("\n}\n", i) + 3] + """
  out.names = winStops({ querySelectorAll: () => [el("x", true), el("summary", true), el("link", false)] }).map((x) => x.name);""")
ok("what is folded away is no stop", got is None or got.get("names") == ["x", "summary"], got)

# starting a print on a phone on its side: "The build plate is empty" lay over the button "Start print"
rule = re.search(r"max-width: 700px\) and \(max-height: 440px\) \{(.*?)\n\}", css["printview.css"], re.S)
ok("the buttons stand in one row there, the tick above them", rule and "rpempty { bottom: 60px" in rule[1] and "flex-wrap: nowrap" in rule[1] and "pshot:not(.is3d) { height: 72px" in rule[1])
done()
