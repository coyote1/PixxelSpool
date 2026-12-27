"""The card of a color (stock, minimum, "+N to the shopping list"): counted when the page "Colors" was last looked at, it showed 1 in
stock after three more had come in and put 3 too many on the list. It opens with what is known and follows what changes."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"


def function(file, name):
    m = re.search(rf"^(?:async )?function {name}\([^\n]*(?:\}}$|\n.*?^\}})", (JS / file).read_text(encoding="utf-8"), re.M | re.S)
    return m.group(0)


CODE = """
var out = { shown: [] }, stock = 1, tr = (t) => t, L = (t) => t, toast = () => {}, spoolsOf = () => [], drawCatalog = () => {}, view = "storage";
var catalogData = [{ products: [{ id: 5, owned: 1 }] }], catSheet = null, answers = [];
var api = () => new Promise((yes) => answers.push(() => yes([{ products: [{ id: 5, owned: stock }] }])));
var drawCatSheet = () => out.shown.push(catalogData[0].products[0].owned), openCatSheet = (pid, p) => { catSheet = { pid }; drawCatSheet(); };
%s
var rest = async () => { for (let i = 0; i < 20; i++) await null; };
(async () => {
  stock = 4; openColor(5); await rest(); out.at_once = out.shown.join();
  answers.forEach((yes) => yes()); await rest(); out.then = out.shown.join();
})();
""" % "\n".join(function(*f) for f in (("status.js", "openColor"), ("catalog.js", "loadCatalog")))
node = shutil.which("node")
if node or sys.platform == "darwin":
    run, text = ([node], CODE + "\nsetTimeout(() => console.log(JSON.stringify(out)), 50);") if node else (["/usr/bin/osascript", "-l", "JavaScript"],
        f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))""")
    file = f"{DATA}/card.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("it opens at once, with what is known", got.get("at_once") == "1", got or r.stderr)
    ok("then with what is there now", got.get("then") == "1,4", got or r.stderr)
news = (JS / "news.js").read_text(encoding="utf-8")
after = re.search(r"loadInsights\(\)\.then\(\(ok\) => \{.*", news[news.index("async function refresh()"):]).group(0)
ok("the colors and the open card are drawn again once the shopping list has arrived", "drawCatalog()" in after and "drawCatSheet(" in after, after)
ok("an open card is counted anew with every change, on any page", re.search(r'if \(view === "catalog" \|\| catSheet[^\n]*loadCatalog\(\)', news) is not None)
done()
