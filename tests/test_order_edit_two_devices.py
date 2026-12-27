"""A recorded order corrected in its window while another device corrects it too: only what was changed in the window is sent, and colors
(or a purchase from another shop) that are others by now are not overwritten."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, Client, begin, done, new_spool, ok

begin(update_check=False)
from filament_tool import db, main, settings

web = Client(main.app)
p1, p2, p3 = [r["id"] for r in db.connect().execute("SELECT id FROM products ORDER BY id LIMIT 3")]
line = lambda p, qty=1, total=20.0: {"id": p, "name": f"c{p}", "qty": qty, "total": total, "price": total / qty, "refill": False}
settings.save({"orders": [{"id": "o1", "date": "2026-01-05", "items": [line(p1), line(p2)], "shipping": 5, "credits_used": 0, "credits_earned": 0, "credits_booked": True, "subtotal": 40, "total": 45}],
               "shop_list": []})
now = lambda oid="o1": next(o for o in settings.load()["orders"] if o["id"] == oid)
opened = web.get("/api/orders/o1/lines").json()["lines"]
send = lambda ls: [{"id": x["id"], "qty": x["qty"], "total": x["total"], "refill": x["refill"]} for x in ls]
r = web.patch("/api/orders/o1", json={"items": send(opened) + [{"id": p3, "qty": 1, "total": "9", "refill": False}], "was": opened})
ok("one device adds a color", r.status_code == 200 and [i["id"] for i in now()["items"]] == [p1, p2, p3], r.text)
r = web.patch("/api/orders/o1", json={"items": send(opened[:1]), "was": opened})
ok("the other one unticks a color of the old list: refused, nothing is lost", r.status_code >= 400 and "meantime" in r.text and [i["id"] for i in now()["items"]] == [p1, p2, p3], r.text)
r = web.patch("/api/orders/o1", json={"shipping": "7"})
ok("only the shipping: the colors stay", r.status_code == 200 and now()["shipping"] == 7 and len(now()["items"]) == 3, r.text)
opened = web.get("/api/orders/o1/lines").json()["lines"]
r = web.patch("/api/orders/o1", json={"items": send(opened[:2]), "was": opened})
ok("opened anew: goes", r.status_code == 200 and [i["id"] for i in now()["items"]] == [p1, p2], r.text)
r = web.patch("/api/orders/o1", json={"items": send(opened[:1])})
ok("without the list it opened with, as before", r.status_code == 200 and len(now()["items"]) == 1, r.text)

# a purchase from another shop
a, b = new_spool(product_id=p1), new_spool(product_id=p2)
buy = lambda **k: web.post("/api/orders/shop", json={"shop": "Shop", "date": "2026-01-06", "shipping": 0, "goods_lines": [], "lines": [{"id": p1, "total": 10, "spools": [a]}], **k})
o = buy().json()
was = {k: o.get(k) for k in ("date", "supplier", "shipping", "subtotal", "items", "goods_lines")}
two = [{"id": p1, "total": 10, "spools": [a]}, {"id": p2, "total": 12, "spools": [b]}]
r = buy(edit=o["id"], was=was, lines=two)
ok("a purchase: one device adds a spool", r.status_code == 200 and len(now(o["id"])["items"]) == 2, r.text)
r = buy(edit=o["id"], was=was, shipping=3)
ok("the other one still has the old one open: refused", r.status_code >= 400 and "meantime" in r.text and len(now(o["id"])["items"]) == 2 and now(o["id"])["shipping"] == 0, r.text)
o = now(o["id"])
r = buy(edit=o["id"], was={k: o.get(k) for k in was}, shipping=3, lines=two)
ok("opened anew: goes", r.status_code == 200 and now(o["id"])["shipping"] == 3, r.text)

# the window: what it sends
js = lambda n: (ROOT / "filament_tool" / "static" / "js" / n).read_text()
ok("the purchase window sends what it opened with", "...(ed ? { was: {" in js("suppliers.js"))
text = js("orders.js")
ok("the order window sends only what changed", "body: changed() }" in text and "const edNow = " in text)
if "const edNow = " in text:
    part = text[text.index("  const edNow = "):text.index("  wrap.onclick = async (e) => {\n    const rf")]
    code = """var out = {}, F = { "#oDay": "2026-01-05", "#oShip": "5,00", "#oGift": "0,00", "#oUsed": "0", "#oEarn": "0" }, $ = (q) => ({ value: F[q] }), list = [{ id: 1, qty: 1, total: "20,00", refill: false }], itemsNow = () => list.map((x) => ({ ...x })),
      ed = { lines: [{ id: 1, qty: 1, total: 20, refill: false, name: "x" }] };
    %s
    %s
    edWas = edNow(); out.none = JSON.stringify(changed());
    F["#oGift"] = "5"; out.gift = JSON.stringify(changed());
    list[0].qty = 2; out.items = JSON.stringify(changed());""" % (part, next(x for x in js("suppliers.js").splitlines() if x.startswith("const changedOnly = ")))
    node = shutil.which("node")
    run = [node] if node else ["/usr/bin/osascript", "-l", "JavaScript"] if sys.platform == "darwin" else None
    if run:
        open(f"{DATA}/ed.js", "w").write("{" + code + "\nconsole.log(JSON.stringify(out)); }" if node else
             f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps('var out = {}; try {' + code + '} catch (e) { out.error = e + " line " + e.line; }')}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))""")
        r = subprocess.run([*run, f"{DATA}/ed.js"], capture_output=True, text=True, timeout=60)
        got = json.loads(r.stdout or "{}")
        ok("nothing changed: nothing sent", got.get("none") == "{}", got or r.stderr)
        ok("one field changed: only that one", got.get("gift") == '{"gift":"5"}', got)
        ok("the colors go with those it opened with", json.loads(got.get("items") or "{}") == {"items": [{"id": 1, "qty": 2, "total": "20,00", "refill": False}], "gift": "5", "was": [{"id": 1, "qty": 1, "total": 20, "refill": False}]}, got)
done()
