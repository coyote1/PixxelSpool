"""Amounts of a print by hand (usageEditor in prints.js), run with its own functions: "12,5" is twelve and a half in every browser.
A number field drops the comma in a browser that is not in the language of the app, and 125 g were saved."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
js = lambda n: (ROOT / "filament_tool" / "static" / "js" / n).read_text(encoding="utf-8")
prints, prices, units = js("prints.js"), js("prices.js"), js("units.js")
editor = prints[prints.index("function usageEditor("):prints.index("async function savePrintName")]
field = re.search(r"<input [^>]*inputmode=\"decimal\"", editor).group(0)
ok("the field is a text field with the number keys of a phone", 'type="text"' in field and 'type="number"' not in editor, field)
line = lambda text, start: re.search(rf"^ *const {start} = .*$", text, re.M).group(0)
CODE = "var out = {}, WUNIT = () => 'g', CUR = () => '€', OZ = 28.349523125;\n" + "\n".join((
    prices[prices.index("function plainNum("):prices.index("const numOf")], line(units, "outW"), line(units, "gramsIn"), line(editor, "gramsOf"),
    "var rowsEl = null, bad = (v) => { rowsEl = { querySelectorAll: () => [{ value: v }] }; " + line(editor, "bad") + " return !!bad; };")) + """
["12,5", "12.5", "30", "1,000", "1.000", "0,4", ""].forEach((v) => (out[v] = bad(v) ? "bad" : gramsOf({ value: v, dataset: {} })));
["-5", "1e", "abc", ","].forEach((v) => (out[v] = bad(v)));
out.kept = gramsOf({ value: "12,3", defaultValue: "12,3", dataset: { g: "12.34" } });
"""
node = shutil.which("node")
if node:
    run, text = [node], CODE + "\nconsole.log(JSON.stringify(out));"
elif sys.platform == "darwin":
    run, text = ["/usr/bin/osascript", "-l", "JavaScript"], CODE + "\nJSON.stringify(out)"
else:
    run = None
if run:
    file = f"{DATA}/amounts.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    for v, want in (("12,5", 12.5), ("12.5", 12.5), ("30", 30), ("1,000", 1000), ("1.000", 1000), ("0,4", .4), ("", 0), ("kept", 12.34)):
        ok(f"“{v}”", got.get(v) == want, got or r.stderr)
    for v in ("-5", "1e", "abc", ","):
        ok(f"“{v}” is said, not saved", got.get(v) is True, got or r.stderr)
done()
