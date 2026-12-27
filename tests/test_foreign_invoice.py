"""An invoice in another currency than the settings: PixxelSpool asks what it came to, and everything it books adds up to that."""
from helper import Client, begin, done, ok
from filament_tool import db, invoice, main, settings

begin()
c = Client(main.app)
db.backup = lambda *a, **k: None
invoice.text_of = lambda data: data.split(b"%%", 1)[1].decode()


def pdf(no, lines, total, cur="CHF ", ship=0, less=0, credit=0):
    m = lambda v: f"{cur}{v:.2f}"
    rows = [x for name, sku, variant, qty, each in lines for x in (name, f"SKU: {sku}", f"Variant: {variant}", f"{qty} {m(each)} {m(each * qty)}")]
    return ("%PDF-1.4%%" + "\n".join(["Bambulab GmbH", f"Order Number: {no}", f"Invoice Number: I{no}", "Payment Date: 2026-12-01", "Items Qty Price Total", *rows,
                                      f"Items Subtotal {m(sum(q * e for *_, q, e in lines))}", *([f"Shipping {m(ship)}"] if ship else []),
                                      *([f"Order Discount {m(less)}"] if less else []), *([f"Use credit {m(credit)}"] if credit else []),
                                      f"Grand total {m(total)}"])).encode()


def read(data, **q):
    r = c.post("/api/invoice/read" + ("?" + "&".join(f"{k}={v}" for k, v in q.items()) if q else ""), data=data, headers={"Content-Type": "application/pdf"})
    return r.status_code, r.json()


def order(oid):
    return next(o for o in settings.load()["orders"] if o["id"] == oid)


with db.session(write=True) as conn:
    known = [tuple(r) for r in conn.execute("SELECT id, variant_id FROM products WHERE variant_id LIKE 'A00-%' LIMIT 3")]
    if len(known) < 3:
        ids = [r[0] for r in conn.execute("SELECT id FROM products LIMIT 3")]
        known = [(i, f"A00-X{n}") for n, i in enumerate(ids)]
        conn.executemany("UPDATE products SET variant_id = ? WHERE id = ?", [(v, i) for i, v in known])
fil = lambda n, qty, each: ("PLA Basic", f"{known[n][1]}-1.75-1000-SPL", "Color / 1 kg", qty, each)
settings.save({"currency": "€"})

# which currencies are the same one
for cur, mine, same in (("CHF", "€", False), ("€", "€", True), ("€", "EUR", True), ("€", "", True), ("$", "US$", True), ("$", "CA$", True), ("CHF", "CHF", True),
                        ("CHF", "Fr.", True), ("€", "kr", False), ("£", "GBP", True), ("", "€", True)):
    ok(f"{cur or 'none'} with {mine or 'nothing'} in the settings", (invoice.foreign({"currency": cur, "total": 5}, mine) is None) == same)

# in the own currency nothing is asked and nothing changes
code, d = read(pdf("EU1", [fil(0, 1, 20)], 20, cur="€"))
ok("own currency: no question", code == 200 and "foreign" not in d and d["items"][0]["total"] == 20, d)

# an invoice of its own: 3 lines that do not divide evenly
A = pdf("CH1", [fil(0, 1, 16.99), fil(1, 2, 16.99), fil(2, 1, 21.49)], 72.46)
code, d = read(A)
ok("another currency: it asks", code == 200 and d.get("foreign") == {"currency": "CHF", "amount": 72.46}, d.get("foreign"))
code, d = read(A, paid=77.77)
ok("no question once it is said", code == 200 and "foreign" not in d, d.get("foreign"))
ok("the prices add up to what was paid", round(sum(i["total"] for i in d["items"]), 2) == 77.77 and d["shipping"] == 0 and d["filament_total"] == 77.77, d["items"])
r = c.post("/api/invoice/apply", json={"token": d["token"], "order": "new", "spools": [], "paid": 77.77})
o = order(r.json()["order"])
ok("booked in the own currency", o["total"] == 77.77 and o["shipping"] == 0, o)
ok("the order knows what it was", o["invoice"]["exchange"]["currency"] == "CHF" and o["invoice"]["exchange"]["amount"] == 72.46, o["invoice"])

# the next one: the rate of the last as a hint, never taken by itself
B = pdf("CH2", [fil(0, 2, 20)], 45, ship=10, credit=5)
code, d = read(B)
ok("the last rate as a hint", d["foreign"].get("about") == round(45 * 77.77 / 72.46, 2) and "paid" not in d["foreign"], d["foreign"])
for paid in (40.5, 48.6, 7200):
    code, d = read(B, paid=paid)
    ok(f"shipping and credits, {paid} paid: adds up", abs(sum(i["total"] for i in d["items"]) + d["shipping"] - 5 * d["invoice"]["exchange"]["rate"] - paid) < 0.006 and d["credits_used"] == 500, d)
    ok(f"shipping, {paid} paid: what the invoice says", abs(d["shipping"] - 10 * paid / 45) < 0.03, d)

# credits redeemed and no shipping: none may come out of it, and the number of credits stays right
for goods, cred, paid in ((200, 50, 34.5), (200, 50, 3.1), (20, 5, 15.08), (20, 5, 30000)):
    code, d = read(pdf("CR1", [fil(0, 1, goods)], goods - cred, credit=cred), paid=paid)
    got = d["items"][0]["total"]
    ok(f"{cred} of {goods} with credits, {paid} paid", d["shipping"] == 0 and d["credits_used"] == cred * 100 and abs(got - goods * paid / (goods - cred)) < 0.02, d)
code, d = read(pdf("CR2", [fil(0, 1, 200)], 150, credit=50), paid=34.5)
r = c.post("/api/orders", json={"items": [{"id": i["id"], "qty": i["qty"], "total": i["total"], "refill": False} for i in d["items"]], "shipping": d["shipping"],
                                "credits_used": d["credits_used"], "invoice": d["token"], "paid": 34.5})
o = r.json()["order"]
ok("the order comes to what was paid", abs(o["total"] - 34.5) < 0.011 and abs(o["items"][0]["paid"] - 34.5) < 0.011, o)
r = c.request("PATCH", "/api/orders/" + o["id"], json={"shipping": 1})
ok("changed later: still the worth of the credits", abs(order(o["id"])["total"] - 35.5) < 0.011, [r.text[:200], order(o["id"])])

# the same invoice for an order noted before, once more with another amount, taken off again
pid = known[0][0]
c.post("/api/shoplist", json={"product_id": pid, "on": True, "qty": 1})
oid = c.post("/api/orders", json={"items": [{"id": pid, "qty": 1, "total": 46}], "credits_used": 0}).json()["order"]["id"]
P = pdf("CR3", [fil(0, 1, 200)], 150, credit=50)
for paid in (34.5, 35.5):
    code, d = read(P, order=oid, paid=paid)
    r = c.post("/api/invoice/apply", json={"token": d["token"], "order": oid, "paid": paid})
    ok(f"added to an order, {paid} paid", abs(order(oid)["total"] - paid) < 0.011 and abs(order(oid)["items"][0]["paid"] - paid) < 0.011, [r.text[:200], order(oid)])
c.request("DELETE", f"/api/orders/{oid}/invoice")
c.request("PATCH", "/api/orders/" + oid, json={"shipping": 1})
ok("invoice taken off, then changed: the credits are worth the same", abs(order(oid)["total"] - 36.5) < 0.011, order(oid))
r = c.post("/api/invoice/apply", json={"token": read(pdf("CR4", [fil(0, 1, 40)], 35, credit=5, cur="€"), order=oid)[1]["token"], "order": oid})
ok("then one in the own currency", abs(order(oid)["total"] - 35) < 0.011 and "exchange" not in order(oid), [r.text[:200], order(oid)])

# recording an order with it
code, d = read(B, order="draft", paid=48.6)
r = c.post("/api/orders", json={"items": [{"id": i["id"], "qty": i["qty"], "total": i["total"], "refill": False} for i in d["items"]], "shipping": d["shipping"],
                                "credits_used": 0, "invoice": d["token"], "paid": 48.6})
ok("recorded with the order", r.status_code == 200 and r.json()["order"]["invoice"]["exchange"]["currency"] == "CHF", r.text[:300])
code, d = read(B)
ok("the same invoice again: what was said", d["foreign"].get("paid") == 48.6, d["foreign"])

# the credits expected: 2 for each unit of the shop's currency, whatever currency the orders before were in
settings.save({"orders": []})
for n, (cur, paid) in enumerate((("CHF ", 45), ("€", None), ("€", None), ("€", None), ("CHF ", 45))):
    P = pdf(f"RATE{n}", [fil(0, 2, 250)], 500, cur=cur)
    d = read(P, order="draft", **({"paid": paid} if paid else {}))[1]
    ok(f"credits expected, invoice {n + 1} in {cur}", abs(d["earn_rate"] * (paid or 500) - 1000) < 1, d["earn_rate"])
    c.post("/api/orders", json={"items": [{"id": i["id"], "qty": i["qty"], "total": i["total"]} for i in d["items"]], "credits_earned": 1000, "invoice": d["token"], "paid": paid})

# store credit typed in for the order besides the credits: it stays off, the credits on the invoice are not taken for it
for cur, cred, paid in (("€", 10, None), ("CHF ", 10, 172), ("CHF ", 10, 9.2)):
    settings.save({"orders": [], "shop_list": []})
    c.post("/api/shoplist", json={"product_id": pid, "on": True, "qty": 1})
    x = (paid or 40) / 40
    oid = c.post("/api/orders", json={"items": [{"id": pid, "qty": 1, "total": round(55 * x, 2)}], "credits_used": 1000, "gift": 2}).json()["order"]["id"]
    code, d = read(pdf(f"GIFT{cur}{paid}", [fil(0, 1, 50)], 40, cur=cur, credit=cred), order=oid, **({"paid": paid} if paid else {}))
    c.post("/api/invoice/apply", json={"token": d["token"], "order": oid, "paid": paid})
    ok(f"store credit kept, {paid or 40} paid", order(oid).get("gift") == 2 and abs(order(oid)["total"] - ((paid or 40) - 2)) < 0.011, order(oid))

# with a printer on it: two orders, together what was paid
M = pdf("CH3", [fil(0, 2, 20), ("Bambu Lab A1", "PF-1", "EU plug", 1, 299)], 339)
code, d = read(M, paid=361.13)
r = c.post("/api/invoice/apply", json={"token": d["token"], "order": "new", "spools": [], "paid": 361.13}).json()
two = [o for o in settings.load()["orders"] if o.get("shop_no") == "CH3"]
ok("filament and the rest", len(two) == 2 and round(sum(o["total"] for o in two), 2) == 361.13, [(o["total"], o.get("kind")) for o in two])
rest = next((o for o in two if o.get("kind") == "other"), None)
o = {k: v for k, v in rest.items() if k != "goods_lines"} if rest else {}
ok("only other things", o and o["invoice"]["exchange"]["amount"] == 339, o)

# nonsense is refused and books nothing
n, N = len(settings.load()["orders"]), pdf("CH4", [fil(0, 1, 20)], 20)
for bad in (-5, 1e12, "nan", "inf"):
    code, d = read(N, paid=bad)
    ok(f"paid {bad}: refused", code in (409, 422), (code, d))
tok = read(N)[1]["token"]
for bad in ("12", True, -1, [1], {"a": 1}):
    r = c.post("/api/invoice/apply", json={"token": tok, "order": "new", "spools": [], "paid": bad})
    ok(f"apply with {bad!r}: refused", r.status_code == 409, (r.status_code, r.text[:100]))
r = c.post("/api/invoice/apply", json={"token": tok, "order": "new", "spools": []})
ok("apply without saying what it came to: refused", r.status_code == 409, (r.status_code, r.text[:200]))
r = c.post("/api/orders", json={"items": [{"id": known[0][0], "qty": 1, "total": 20}], "invoice": tok})
ok("the same when recording an order", r.status_code == 409, (r.status_code, r.text[:200]))
ok("nothing booked", len(settings.load()["orders"]) == n)

# a receipt of another shop
R = "%PDF-1.4%%Laden AG | Weg 1 | 8000 Ort\nRechnungsdatum: 01.12.2026\nVersand CHF 5.00\nTotal CHF 55.00\n".encode()
shop = lambda q="": c.post("/api/orders/shop/read" + q, data=R, headers={"Content-Type": "application/pdf"}).json()
d = shop()
ok("a receipt: it asks too", d.get("foreign", {}).get("amount") == 55 and d["foreign"]["currency"] == "CHF", d)
d = shop("?paid=60.5")
ok("and converts", d["total"] == 60.5 and d["shipping"] == 5.5 and "foreign" not in d, d)
done()
