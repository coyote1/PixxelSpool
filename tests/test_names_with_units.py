"""With ounces and °F chosen, the weights and temperatures of a message are converted, but not a name that contains one:
"Spool holder 1kg" is not "Spool holder 2.20 lb". In a push (server) and in the page (its own functions)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
from filament_tool import push, settings        # noqa: E402

settings.save({"lang": "en", "weight_unit": "oz", "temp_unit": "f"})
push._load = lambda: {"subs": [1], "kinds": push.KINDS, "known": push.KINDS}
push.ha_load = lambda: {}
sent = []


class Now:              # what goes out is only noted
    def __init__(self, target, args=(), **k):
        self.run = lambda: target(*args)

    def start(self):
        self.run()


push.threading = type("T", (), {"Thread": Now})
push.send = lambda title, body, *a: sent.append(f"{title} | {body}")
KEYS = {"job": "plancheck:1", "dry": "planneddry:1:1"}
WHY = "The AMS is too warm: 60 °C"
CASES = [("print", "Planned print not started: {0}. {1}", ["Spool holder 1kg", "No longer in the queue"], "Spool holder 1kg"),
         ("dry", "No drying before the planned print: {0}. {1}", ["Spool holder 1kg", WHY], "140"),
         ("dry", "The drying before the planned print ended early: {0}", ["Spool holder 1kg"], "Spool holder 1kg"),
         ("job", "Filament for the planned print not loaded: {0}", ["Spool holder 1kg"], "Spool holder 1kg"),
         ("print", "Print finished: {0}", ["Spool holder 1kg"], "Spool holder 1kg"),
         ("print", "Print on {1} not finished: {0}. Weigh the leftovers and enter them? Estimated: {2} g", ["Box 500 g", "A1", 850], "1.87 lb"),
         ("printer", "{0}", ["The nozzle is above 60 °C"], "140")]
for kind, title, args, want in CASES:
    push.notify(kind, title, args, key=KEYS.get(kind, "k:1"))
    names = [a for a in args if isinstance(a, str) and kind != "printer" and a != WHY]
    ok(f"push: {title}", want in sent[-1] and all(n in sent[-1] for n in names) and "\1" not in sent[-1], sent[-1])

js = {n: (ROOT / "filament_tool" / "static" / "js" / n).read_text() for n in ("core.js", "units.js", "bell.js")}
one = lambda file, start: re.search(rf"^{re.escape(start)}.*?(?:;|\}})(?: *//[^\n]*)?$(?=\n(?:const|function|//|let|async|$))", js[file], re.M | re.S).group(0).replace("const", "var", 1)
code = "\n".join(["var overview = { settings: { weight_unit: 'oz', temp_unit: 'f', decimal: '.' } }, LANG = 'en', DICT = {}, tr = (t) => unitText(t);",
                  *(one("units.js", x) for x in ("const REG", "const WUNIT", "const TUNIT", "const DEC", "const NUMLOC", "const OZ", "const nfix", "function fmtW", "const tconv", "const fmtT ", "function unitText")),
                  *(one("core.js", x) for x in ("const fmt ", "const L =")), one("bell.js", "const nfirst"), one("bell.js", "const ntext"),
                  f"var out = {{ texts: {json.dumps([[k, t, a, KEYS.get(k, 'k:1')] for k, t, a, _ in CASES])}.map(([kind, title, args, key]) => ntext({{ kind, title, args, key }})) }};"])
node = shutil.which("node")
if node:
    run, text = [node], code + "\nconsole.log(JSON.stringify(out));"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = code + "\nJSON.stringify(out)"
else:
    run = None
if run:
    file = f"{DATA}/names.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}").get("texts") or []
    ok("the page's own functions ran", len(got) == len(CASES), r.stderr or got)
    for (kind, title, args, want), t in zip(CASES, got):
        ok(f"page: {title}", want in t and all(a in t for a in args if isinstance(a, str) and kind != "printer" and a != WHY) and "\1" not in t, t)
done()
