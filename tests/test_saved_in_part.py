"""Two devices with the same window open: only what was changed is sent, the rest stays as the other one saved it."""
from helper import Client, begin, done, ok

begin()
from filament_tool.main import app

c = Client(app)
part = lambda: c.get("/api/parts").json()["parts"][0]
pid = c.post("/api/parts", json={"name": "Hotend", "qty": 3, "min": 1, "price": 12.5, "note": "a"}).json()["id"]
c.post("/api/parts", json={"id": pid, "mount": True, "printer": "H2C"})        # meanwhile, on the other device
r = c.post("/api/parts", json={"id": pid, "note": "b"})
p = part()
ok("a new note leaves number, minimum and price", (r.status_code, p["qty"], p["min"], p["price"], p["note"], len(p["mounted"])) == (200, 2, 1, 12.5, "b", 1), p)
c.post("/api/parts", json={"id": pid, "price": ""})
ok("a price taken out is out", part()["price"] is None, part())

kinds = lambda: c.get("/api/push").json()["kinds"]
all_on = kinds()
a, b = all_on[0], all_on[1]
c.put("/api/push/kinds", json={"kind": a, "on": False})
c.put("/api/push/kinds", json={"kind": b, "on": False})
ok("one kind of message off, the others stay", kinds() == all_on[2:], kinds())
c.put("/api/push/kinds", json={"kind": a, "on": True})
ok("and on again", kinds() == [a] + all_on[2:], kinds())
done()
