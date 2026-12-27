"""With ounces chosen, a weight nobody touched is saved as it was: 1000 g are shown as 35.3 oz, and that is 1000.7 g.
And French texts: "Air de la pièce : …" is recognized below "Air de la pièce", its colon has a hard space before it."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, done, ok

JS = ROOT / "filament_tool" / "static" / "js"
words = json.loads((ROOT / "filament_tool" / "locales" / "fr.json").read_text(encoding="utf-8"))
line = lambda file, start: next((x for x in (JS / file).read_text(encoding="utf-8").split("\n") if x.startswith(start)), "").replace("const", "var", 1)
form = re.search(r"^function brandLine\(.*?^\}", (JS / "brands.js").read_text(encoding="utf-8"), re.M | re.S).group(0)
field = lambda i: re.search(rf'<input id="{i}"[^`]*?>', form).group(0)
code = "\n".join(["var overview = { settings: { weight_unit: 'oz' } }, LANG = 'fr', esc = (x) => x, L = (x) => x;",
                  *(line("units.js", x) for x in ("const REG", "const WUNIT", "const OZ", "const inW", "const outW", "const gramsIn")), line("core.js", "const COLON"), line("today.js", "const unprefix"),
                  "var f = { net_g: 1000, spool_g: 183 };",
                  # the two weights of the form as the browser has them, then what is sent for them
                  "var read = (html, typed) => { var v = /value=\"([^\"]*)\"/.exec(html)[1], g = /data-g=\"([^\"]*)\"/.exec(html); return { value: typed || v, defaultValue: v, dataset: g ? { g: g[1] } : {} }; };",
                  "var net = `" + field("bfNet") + "`, spool = `" + field("bfSpool") + "`, fields = { '#bfNet': read(net), '#bfSpool': read(spool) }, $w = (x) => fields[x];",
                  "var send = () => ({ " + re.search(r"net_g: \w+\(.*?\) \?\? \"\"", form).group(0) + ", " + re.search(r"spool_g: \w+\(.*?\) \?\? \"\"", form).group(0) + " });",
                  "var out = { shown: [fields['#bfNet'].value, fields['#bfSpool'].value], same: send() }; fields['#bfSpool'] = read(spool, '7'); out.typed = send();",
                  f"out.room = unprefix({json.dumps(words['Room air: current values'])}, {json.dumps(words['Room air'])});"])
node = shutil.which("node")
if node:
    run, text = [node], code + "\nconsole.log(JSON.stringify(out));"
elif sys.platform == "darwin":
    run, text = ["/usr/bin/osascript", "-l", "JavaScript"], code + "\nJSON.stringify(out)"
else:
    run = None
if run:
    file = f"{DATA}/ounces.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("shown in ounces", got.get("shown") == ["35.3", "6.5"], got or r.stderr)
    ok("saved without a change: the same grams", got.get("same") == {"net_g": 1000, "spool_g": 183}, got.get("same"))
    ok("one typed anew, the other one stays", got.get("typed") == {"net_g": 1000, "spool_g": 198.4}, got.get("typed"))
    ok("French: without the heading in front", got.get("room") == "Valeurs actuelles", got.get("room"))
done()
