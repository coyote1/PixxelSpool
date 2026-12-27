"""The sign-in ended while a window is open (the password was changed on another device): restoring or saving a backup, the import from
Spoolman and attaching a receipt said "login" and nothing else. They lead to the page with the password, as everything else does.
And that page lies over the window: it was behind it, and what was typed or Enter went to the window."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
STATIC = ROOT / "filament_tool" / "static"
region, dialogs, css = ((STATIC / f).read_text(encoding="utf-8") for f in ("js/region.js", "js/dialogs.js", "css/signin.css"))
code = """
var shown = 0, showLogin = () => { shown++; }, L = (t) => t, tr = (t) => t;
%s
var out = [failText({ status: 401 }, { error: "login", login: true }), shown, failText({ status: 401 }, { error: "unknown reader" }), failText({ status: 400 }, { error: "Wrong password" }), shown];
// the windows in the order of the page: "old" was open before the password was asked for, "new" came after it
var Node = { DOCUMENT_POSITION_FOLLOWING: 4 }, login = null, win = (name) => ({ name, matches: () => true }), all = [win("old")];
var document = { querySelector: () => login, querySelectorAll: () => all };
%s
var top_ = () => winTop()?.name || "none";
out.push(top_());
login = { dataset: { mode: "login" }, compareDocumentPosition: (w) => (w.name === "new" ? 4 : 2) }; out.push(top_());
all.push(win("new")); out.push(top_()); login.dataset.mode = "recover"; out.push(top_());
""" % (re.search(r"^function failText\(.*?^\}", region, re.M | re.S).group(0), "\n".join(re.findall(r"^const win(?:Behind|Top) = .*$", dialogs, re.M)))
node = shutil.which("node")
if node or sys.platform == "darwin":
    file = f"{DATA}/out.js"
    open(file, "w", encoding="utf-8").write(code + ("console.log(JSON.stringify(out));" if node else "function run() { return JSON.stringify(out); }"))
    r = subprocess.run([node, file] if node else ["/usr/bin/osascript", "-l", "JavaScript", file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout.strip() or "[]")
    ok("signed out: it is said in words, and the password is asked for", got[:2] == ["Please sign in first", 1], got or r.stderr[:300])
    ok("other refusals as before", got[2:5] == ["unknown reader", "Wrong password", 1], got)
    ok("the window has the keys", got[5:6] == ["old"], got)
    ok("asked for the password: no window has them", got[6:8] == ["none", "none"], got)
    ok("the new recovery code stands in front", got[8:] == ["new"], got)
ok("only the recovery code lies over the page with the password", re.findall(r"^(.*?) \{ z-index: 950", css, re.M) == ['#login[data-mode="recover"] ~ .dlgwrap'], css[:0])
# a file sent while PixxelSpool is away: "Failed to fetch" is all the browser says (api() and the others say it in words)
bare = [f"{f.name}: {m.group(0)[:60]}" for f in sorted((STATIC / "js").glob("*.js")) if f.name != "signin.js"
        for m in re.finditer(r"await fetch\(|=> fetch\(", f.read_text(encoding="utf-8")) if (part := f.read_text(encoding="utf-8")[m.start():m.start() + 420])
        and re.search(r'method: "(POST|PUT)"', part.split(");\n")[0]) and ".catch(" not in part.split(";\n")[0]]
ok("every file that is sent says it when PixxelSpool is not there", not bare, bare)
done()
