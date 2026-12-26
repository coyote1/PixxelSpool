"""A complaint, a supplier and an own line open on two devices: each saves only what was changed there, the server keeps what is not sent."""
from helper import ROOT, Client, begin, done, ok

begin(update_check=False)
from filament_tool import main, settings

web = Client(main.app)
settings.save({"orders": [{"id": "o1", "date": "2026-01-05", "items": [{"id": 1, "name": "A", "qty": 2, "total": 40}, {"id": 2, "name": "B", "qty": 1, "total": 20}],
                           "shipping": 0, "credits_used": 0, "credits_earned": 0, "subtotal": 60, "total": 60}]})
post = lambda p, **k: web.post(p, json=k)
c = post("/api/claims", order="o1", items=[{"id": 1, "n": 0, "qty": 2}], reason="defect", status="open", ticket="A1").json()
post("/api/claims", id=c["id"], status="refund", refund="19.99", ticket="B2")
r = post("/api/claims", id=c["id"], note="photo sent")
got = settings.load()["claims"][0]
ok("a complaint: the note is added, nothing of the other device is lost", r.status_code == 200 and (got["note"], got["status"], got.get("refund"), got["ticket"], got["reason"]) == ("photo sent", "refund", 19.99, "B2", "defect"), got)
ok("its items stay", got["items"] == c["items"] and got.get("closed"), got)
post("/api/claims", id=c["id"], status="open")
got = settings.load()["claims"][0]
ok("open again: no refund, not closed", got["status"] == "open" and "refund" not in got and "closed" not in got, got)
post("/api/claims", id=c["id"], ticket="", note="")
got = settings.load()["claims"][0]
ok("a field emptied is empty", (got["ticket"], got["note"]) == ("", ""), got)

s = post("/api/suppliers", name="Shop", url="https://a.example", carrier="dhl", shipping="4.5", note="x").json()
post("/api/suppliers", id=s["id"], note="customer 5", shipping="3")
r = post("/api/suppliers", id=s["id"], hidden=True)
got = settings.load()["suppliers"][0]
ok("a supplier hidden: the rest stays", r.status_code == 200 and (got["name"], got["url"], got["carrier"], got["shipping"], got["note"], got["hidden"]) == ("Shop", "https://a.example", "dhl", 3, "customer 5", True), got)
post("/api/suppliers", id=s["id"], shipping="", url="")
got = settings.load()["suppliers"][0]
ok("a field emptied is empty", got["shipping"] is None and got["url"] == "" and got["hidden"], got)
r = post("/api/suppliers", id="bambu", note="n")
ok("Bambu Lab, saved for the first time", r.status_code == 200 and r.json()["name"] == "Bambu Lab" and r.json()["note"] == "n", r.text)

ln = post("/api/brands/line", brand="Acme", material="PLA", extra="Silk", net_g=1000, spool_g="", price="10", count_empty=True).json()
post("/api/brands/line", id=ln["id"], spool_g=180, price="12")
r = post("/api/brands/line", id=ln["id"], dry_temp=55)
got = r.json()
ok("an own line: the empty weight entered on the other device stays", r.status_code == 200 and (got["name"], got["brand"], got["spool_g"], got["price"], got["net_g"], got["dry_temp"], got["count_empty"]) == ("Acme PLA Silk", "Acme", 180, 12, 1000, 55, 1), got)
got = post("/api/brands/line", id=ln["id"], brand="Acme", material="PETG", extra="", spool_g="").json()
ok("its name changed, the weight emptied", (got["name"], got["spool_g"], got["price"]) == ("Acme PETG", None, 12), got)
ok("without a name it is refused", post("/api/brands/line", id=ln["id"], brand="", material="PLA", extra="").status_code >= 400 and post("/api/brands/line", net_g=5).status_code >= 400)
ok("one deleted meanwhile, too", post("/api/brands/line", id=99999, price="1").status_code >= 400)
ok("its window sends only what was changed", "changedOnly(now, was)" in (ROOT / "filament_tool" / "static" / "js" / "brands.js").read_text())

js = (ROOT / "filament_tool" / "static" / "js" / "suppliers.js").read_text()
ok("both windows send only what was changed", js.count("changedOnly(") >= 2 and "body: body(" not in js)
done()
