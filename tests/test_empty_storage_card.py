"""A storage without any spool says how to begin: the card steps aside while something is under way and is back as soon as that ends."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
js = {n: (ROOT / "filament_tool" / "static" / "js" / f"{n}.js").read_text() for n in ("storage", "sorting", "select", "batch")}
part = lambda n, name: (re.search(rf"\nfunction {name}\(.*?\n}}\n", js[n], re.S) or [""])[0]
card = part("storage", "drawBare")
ok("the card is drawn on its own", card)
ok("with the storage", "drawBare();" in part("storage", "drawStorage"))
ok("when storing many or arranging starts or ends", "drawBare();" in part("sorting", "drawSortBar") and "drawSortBar();" in part("batch", "drawBatch"))
ok("when a slot was chosen or not", "drawBare();" in part("select", "markPick"))
if card:
    code = """
    const el = { hidden: true }, $ = () => el, L = (x) => x, blankCard = () => "card", patchHtml = (e, h) => { e.html = h; };
    let pick = null, mode = 0, overview = null, spools = []; const tidyMode = () => mode, allSpools = () => spools;""" + card + """
    const see = () => { drawBare(); return !el.hidden; };
    out.nothing = see(); overview = {}; out.first = see(); mode = 1; out.many = see(); mode = 0; out.cancelled = see();
    pick = {}; out.pick = see(); pick = null; out.picked = see(); spools = [1]; out.spool = see();"""
    node = shutil.which("node")
    run = [node] if node else ["/usr/bin/osascript", "-l", "JavaScript"] if sys.platform == "darwin" else None
    if run:
        full = "var out = {}; try {" + code + "} catch (e) { out.error = String(e); }"
        open(f"{DATA}/card.js", "w").write(full + "\nconsole.log(JSON.stringify(out));" if node else
            f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(full)}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))""")
        r = subprocess.run([*run, f"{DATA}/card.js"], capture_output=True, text=True, timeout=60)
        got = json.loads(r.stdout or "{}")
        ok("there without spools, away in between, back afterwards", got == {"nothing": False, "first": True, "many": False, "cancelled": True, "pick": False, "picked": True, "spool": False}, got or r.stderr)
done()
