"""A swap that was asked about ("Swap the two?", from the card of a spool or in the stock check) while another device moves one of the
two: the question names two places, and only spools that still lie there are swapped."""
import re
from helper import ROOT, Client, begin, done, ok

begin(update_check=False)
from filament_tool import db, logic, main

web = Client(main.app)
with db.session(write=True) as conn:
    cab = [r["id"] for r in conn.execute("SELECT id FROM slots WHERE kind = 'cabinet' ORDER BY id LIMIT 2")]
    shelf = conn.execute("SELECT id FROM slots WHERE kind != 'cabinet' LIMIT 1").fetchone()["id"]
    pids = [r["id"] for r in conn.execute("SELECT id FROM products ORDER BY id LIMIT 2")]
    a, b = (conn.execute("INSERT INTO spools (product_id, slot_id, in_cabinet, status) VALUES (?, ?, 1, 'stored')", (p, s)).lastrowid for p, s in zip(pids, cab))


def put(one, two) -> None:
    with db.session(write=True) as c:
        c.execute("UPDATE spools SET slot_id = NULL, in_cabinet = 0")
        for i, s in ((a, one), (b, two)):
            c.execute("UPDATE spools SET slot_id = ?, in_cabinet = ? WHERE id = ?", (s, int(s in cab), i))


where = lambda: [logic.get_spool(db.connect(), x)["slot_id"] for x in (a, b)]
swap = lambda at: web.post(f"/api/spools/{a}/swapwith", json={"other": b, "at": at})
put(cab[0], shelf)
r = swap(cab)
ok("the other one went to the reserve: refused, nothing moves", r.status_code >= 400 and "another device" in r.text and where() == [cab[0], shelf], (r.text, where()))
put(None, cab[1])
r = swap([None, cab[1]])
ok("a spool without a place: asked with none, swapped", r.status_code == 200 and where()[0] == cab[1], (r.text, where()))
put(cab[0], cab[1])
r = swap([None, cab[1]])
ok("it has a place by now: refused", r.status_code >= 400 and where() == cab, (r.text, where()))
for bad in (5, "x", [], [cab[0]], {}):
    r = swap(bad)
    ok(f"no two places ({bad}): refused", r.status_code >= 400 and where() == cab, (r.text, where()))
r = swap(cab)
ok("both still there: swapped", r.status_code == 200 and where() == cab[::-1], (r.text, where()))

# every place of the page that asks for a swap sends the two places along
js = {f.name: f.read_text() for f in (ROOT / "filament_tool" / "static" / "js").glob("*.js")}
calls = [(n, line.strip()) for n, t in js.items() for line in t.splitlines() if re.search(r"/swapwith`, \{", line)]
ok("the calls are found", len(calls) == 3, calls)
ok("each with the two places", all(re.search(r"\bat\b", x.split("body:")[1]) for _, x in calls), calls)
acts = [x for t in js.values() for x in re.findall(r'spoolAction\(a, "swapwith:"[^;]*;', t)]
ok("and each question from the storage", len(acts) == 3 and all(", at(" in x for x in acts), acts)
done()
