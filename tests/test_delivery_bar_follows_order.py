"""The bar of a delivery being scanned, while its order is corrected: a color taken out of the order did not come in."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
text = (ROOT / "filament_tool" / "static" / "js" / "orders.js").read_text()
ok("the bar follows its order", "function delivFollow(" in text and "delivFollow(deliv, " in text)
ok("only once the shopping list is as new as the order", text.find("delivFollow(deliv, ") > text.index("function drawInsights("))
if "function delivFollow(" in text:
    part = text[text.index("function delivFollow("):text.index("function drawDelivery()")]
    code = part + """
    const items = (...n) => ({ items: n.map(([id, qty]) => ({ id, qty })) }), show = (d) => d.items.map((x) => [x.id, x.want, x.from]);
    const bar = (parcel) => ({ parcel, last: 2, items: [{ id: 1, want: 2, from: 3 }, { id: 2, want: 1, from: 1 }] });
    let d = bar("");
    out.first = delivFollow(d, items([1, 3], [2, 1]));
    out.again = delivFollow(d, items([1, 3], [2, 1])); out.same = show(d); out.last = d.last;
    out.gone = delivFollow(d, items([1, 3], [5, 1])); out.goneItems = show(d); out.goneLast = d.last ?? null;
    d = bar(""); d.items[0].want = 3; delivFollow(d, items([1, 3], [2, 1])); delivFollow(d, items([1, 2], [2, 4])); out.number = show(d);
    d = bar("p1"); delivFollow(d, items([1, 3], [2, 1])); delivFollow(d, items([1, 1], [2, 4])); out.parcel = show(d);
    d = bar(""); delivFollow(d, items([1, 1], [1, 2], [2, 1])); out.twice = show(d);
    d = bar(""); out.none = delivFollow(d, undefined); out.noneItems = show(d);"""
    node = shutil.which("node")
    run = [node] if node else ["/usr/bin/osascript", "-l", "JavaScript"] if sys.platform == "darwin" else None
    if run:
        full = "var out = {}; try {" + code + "} catch (e) { out.error = String(e); }"
        open(f"{DATA}/bar.js", "w").write(full + "\nconsole.log(JSON.stringify(out));" if node else
            f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(full)}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))""")
        r = subprocess.run([*run, f"{DATA}/bar.js"], capture_output=True, text=True, timeout=60)
        got = json.loads(r.stdout or "{}")
        ok("nothing changed: as it was", not got.get("again") and got.get("same") == [[1, 2, 3], [2, 1, 1]] and got.get("last") == 2, got or r.stderr)
        ok("a color taken out leaves the bar", got.get("gone") and got.get("goneItems") == [[1, 2, 3]] and got.get("goneLast") is None, got)
        ok("another number", got.get("number") == [[1, 2, 2], [2, 4, 4]], got)
        ok("one parcel: more of it are not in it, fewer are", got.get("parcel") == [[1, 1, 1], [2, 1, 4]], got)
        ok("a color twice in the order (spool and refill)", got.get("twice") == [[1, 2, 3], [2, 1, 1]], got)
        ok("an order that was never recorded", not got.get("none") and len(got.get("noneItems") or []) == 2, got)
done()
