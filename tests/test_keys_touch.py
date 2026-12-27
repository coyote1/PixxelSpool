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
  keys.length = 0; winOpen(wrap, box, { focus: false, esc: () => {}, key: () => { heard++; } });
  field = true; out.blank = press("Enter", 100); field = false; press("3", 100); out.letter = press("Enter", 110);
  field = true; out.typed = press(" ", 100); press("3", 120); out.scan = press("Enter", 140);""")
ok("the key that opened a window does not answer it", got is None or [got.get(k) for k in ("held", "held2", "twice", "space")] == [[0, 1]] * 4, got)
ok("a press of its own does, and a space can be typed at once", got is None or [got.get(k) for k in ("own", "ownheld", "typed")] == [[1, 0]] * 3, got)

ok("nor in an empty field, nor after a letter on a button", got is None or [got.get(k) for k in ("blank", "letter")] == [[0, 1]] * 2, got)
ok("what was typed at once and its Enter count (a quick hand, a scanner that types)", got is None or got.get("scan") == [1, 0], got)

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


# texts that were too pale: at least 4.5 : 1 in light and in dark
def hexes(block):
    return dict(re.findall(r"--([a-z-]+): (#[0-9a-f]{6}|#[0-9a-f]{3})\b", block))


def rgb(h):
    h = h.lstrip("#"); h = h if len(h) == 6 else "".join(x * 2 for x in h)
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)]


def mix(a, b, part):
    return [x * part + y * (1 - part) for x, y in zip(a, b)]


def ratio(a, b):
    lum = lambda c: sum(w * ((v / 255) / 12.92 if v / 255 <= .03928 else ((v / 255 + .055) / 1.055) ** 2.4) for w, v in zip((.2126, .7152, .0722), c))
    x, y = lum(a) + .05, lum(b) + .05
    return max(x, y) / min(x, y)


base = css["base.css"]
light, dark = hexes(base[base.index("--muted"):base.index("@media (prefers-color-scheme: dark)")]), hexes(base[base.index(':root[data-theme="dark"]'):])
dark["warn-ink"] = dark["warn"]
heat = re.search(r"\.ctltile\.heating > b \{ color: var\(--([a-z-]+)\)", css["control.css"])
fade = float(re.search(r"\.pbat\.old \{ opacity: ([.\d]+)", css["chips.css"])[1])
for name, t in (("light", light), ("dark", dark)):
    card, tile = rgb(t["card"]), mix(rgb("#ff9f0a"), rgb(t["card"]), .16)
    ok(f"the temperature of a heating nozzle, {name}", heat and ratio(rgb(t[heat[1]] if name == "light" else "#ff9f0a"), tile) >= 4.5)
    ok(f"the battery as last heard, {name}", ratio(mix(rgb(t["quiet"]), card, fade), card) >= 4.5, ratio(mix(rgb(t["quiet"]), card, fade), card))
ok("in the dark it was readable and stays as orange as before", css["control.css"].count(".ctltile.heating > b { color: #ff9f0a; }") == 2)
ok("nozzle, weight and time of a waiting print are not faded", not re.search(r"\.qwait [^{]*\.qmeta[^{]*\{ opacity", css["queue.css"]))

# the number of spools in an order: with the keyboard nothing showed that the field had the focus
ok("the ring is around − 2 +", ".ordnew .orditems .cestep:has(input:focus-visible) { box-shadow: inset 0 0 0 2px var(--accent); }" in css["a11y.css"])

# phones: × of every window 34 px, small buttons 30 px, − and + of a temperature 30 px; a heading of the options took a tap on its text only
coarse = "".join(re.findall(r"@media \(pointer: coarse\) \{(.*?)\n\}", css["a11y.css"], re.S))
area = re.search(r":where\(([^{]*)\)::after \{ content: \"\"; position: absolute; inset: -5px 0; \}", coarse)
ok("small buttons take a tap 5 px around them", area and all(x in area[1] for x in ("button.small", ".sheetx", ".rpdots", ".ctlstep button")), area and area[1])
ok("not the × of the page of a spool: it is 40 px and stands without a place of its own", area and ".sheetx:not(.sptop .sheetx)" in area[1])
ok("a heading of the options takes it on the whole row", "#tools .tool.optfold > h3.fold::after { content: \"\"; position: absolute;" in coarse)
# 34 px to look at and 40 px to the finger: made taller, the order did not stand in line with its prices and every page with tabs moved down
ok("− and + in an order take a tap on 40 px and look as before", ".ordnew .orditems .cestep button::after { content: \"\"; position: absolute; inset: -3px -3px -3px 0; }" in coarse and ".ordnew .orditems .cestep { height: 34px" not in coarse and "cestep { height: 40px" not in css["rows.css"])
ok("the tabs too, and the › of the last one in the statistics stays", ".seg-chips > button::before { content: \"\"; position: absolute; inset: -3px 0; }" in coarse and "min-height: 40px" not in coarse)

# Windows with high contrast takes every background away: all spools were black, the sliders and switches without a mark
forced = "".join(re.findall(r"@media \(forced-colors: active\) \{(.*?)\n\}", css["a11y.css"], re.S))
ok("the colors of the filaments stay", re.search(r'\[style\*="background"\][^{]*input\[type=range\][^{]*\{ forced-color-adjust: none', forced))

# the shopping list to be shared: a screen reader said "text field" and nothing else
fields = re.findall(r"<textarea[^>]*readonly[^>]*>", (STATIC / "js" / "orders.js").read_text(encoding="utf-8"))
ok("the list has a name", fields and all("aria-label=" in x for x in fields), fields)
done()
