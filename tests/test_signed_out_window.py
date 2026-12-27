"""The sign-in ended while a window is open (the password was changed on another device): restoring or saving a backup, the import from
Spoolman and attaching a receipt said "login" and nothing else. They lead to the page with the password, as everything else does."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
region = (ROOT / "filament_tool" / "static" / "js" / "region.js").read_text(encoding="utf-8")
code = """
var shown = 0, showLogin = () => { shown++; }, L = (t) => t, tr = (t) => t;
%s
var out = [failText({ status: 401 }, { error: "login", login: true }), shown, failText({ status: 401 }, { error: "unknown reader" }), failText({ status: 400 }, { error: "Wrong password" }), shown];
""" % re.search(r"^function failText\(.*?^\}", region, re.M | re.S).group(0)
node = shutil.which("node")
if node or sys.platform == "darwin":
    file = f"{DATA}/out.js"
    open(file, "w", encoding="utf-8").write(code + ("console.log(JSON.stringify(out));" if node else "function run() { return JSON.stringify(out); }"))
    r = subprocess.run([node, file] if node else ["/usr/bin/osascript", "-l", "JavaScript", file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout.strip() or "[]")
    ok("signed out: it is said in words, and the password is asked for", got[:2] == ["Please sign in first", 1], got or r.stderr[:300])
    ok("other refusals as before", got[2:] == ["unknown reader", "Wrong password", 1], got)
done()
