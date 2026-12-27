"""An almost empty spool: its card says "tap Empty" only while it has that button (in use). A stored one said so, too,
but there is only "Mark as empty" in the menu."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
spool = (ROOT / "filament_tool" / "static" / "js" / "spool.js").read_text(encoding="utf-8")
card = spool[spool.index("function renderSpool("):spool.index("function bindSpool(")]
hint = re.search(r'low_remain_pct \? `<div class="msg">\$\{(.*?)\}</div>`', card).group(1)
parts = [m.group(0) for m in re.finditer(r"^const (?:amsTag|lowHint) = .*$", spool, re.M)]
node = shutil.which("node")
spools = {"in the AMS": {"status": "in_use"}, "taken out": {"status": "in_use", "needs_return": 1}, "stored": {"status": "stored"},
          "in use, weighed": {"status": "in_use", "weighed": 1}, "in use, own tag": {"status": "in_use", "tray_uid": "NFC-1"}}
want = {"in the AMS": "tap", "taken out": "tap", "stored": "low", "in use, weighed": "low", "in use, own tag": "low"}
if node or sys.platform == "darwin":
    code = "var T = () => 'tap', L = () => 'low';\n" + "\n".join(parts) + f"""
var out = Object.fromEntries(Object.entries({json.dumps(spools)}).map(([k, x]) => {{ const s = {{ tray_uid: "0A", ...x }}; return [k, {hint}]; }}));
"""
    file = f"{DATA}/low.js"
    open(file, "w", encoding="utf-8").write(code + ("console.log(JSON.stringify(out));" if node else "JSON.stringify(out)"))
    r = subprocess.run([node, file] if node else ["/usr/bin/osascript", "-l", "JavaScript", file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    for k, w in want.items():
        ok(k, got.get(k) == w, got.get(k) or r.stderr[:200])
done()
