"""The slot of an AMS in a message, behind the name of its printer: in the chosen language, in Spanish "Ranura" (a "Hueco" is in the storage).
The bell made "External Rolle" of an external spool, a push stayed in English."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok
from filament_tool import push, settings

begin()
SLOT, HOLDER = "H2C · AMS 1 · Slot 2", "H2C · External spool"
want = {"de": ("H2C · AMS 1 · Platz 2", "H2C · Externe Spule"), "es": ("H2C · AMS 1 · Ranura 2", "H2C · Bobina externa"),
        "fr": ("H2C · AMS 1 · Emplacement 2", "H2C · Bobine externe"), "nl": ("H2C · AMS 1 · Plek 2", "H2C · Externe spoel"), "en": (SLOT, HOLDER)}
core = (ROOT / "filament_tool" / "static" / "js" / "core.js").read_text(encoding="utf-8")
tr = re.search(r"^function tr0\(.*?^\}", core, re.M | re.S).group(0)
node = shutil.which("node")
for lang, both in want.items():
    settings.save({"lang": lang})
    got = tuple(push._tr(x) for x in (SLOT, HOLDER))
    ok(f"{lang}: push", got == both, got)
    if lang == "en" or not (node or sys.platform == "darwin"):
        continue
    words = (ROOT / "filament_tool" / "locales" / f"{lang}.json").read_text(encoding="utf-8")
    code = f"var LANG = '{lang}', DICT = {words}, PATS, fmt = (s, a) => String(s).replace(/\\{{(\\d)\\}}/g, (m, i) => (a[i] ?? m)), tr = tr0;\n{tr}\nvar out = {json.dumps([SLOT, HOLDER])}.map((x) => tr0(x));\n"
    file = f"{DATA}/slots.js"
    open(file, "w", encoding="utf-8").write(code + ("console.log(JSON.stringify(out));" if node else "JSON.stringify(out)"))
    r = subprocess.run([node, file] if node else ["/usr/bin/osascript", "-l", "JavaScript", file], capture_output=True, text=True, timeout=60)
    got = tuple(json.loads(r.stdout or "[]"))
    ok(f"{lang}: bell", got == both, got or r.stderr)
done()
