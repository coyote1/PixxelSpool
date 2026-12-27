"""Amounts of a print entered by hand change what is left on a spool. The open pages have to hear it: they went on showing the old
rest (enough for the next print) until something else changed. The same for a print removed or brought back ("Today")."""
from helper import Client, begin, done, new_spool, ok, spool

begin(update_check=False)
from filament_tool import db, main
from filament_tool.api import prints as api

s = new_spool(remain_pct=50)
with db.session() as conn:
    conn.execute("INSERT INTO prints (ts, task, name, state, grams, detail, printer) VALUES (datetime('now', 'localtime'), 'a|1', 'Vase', 'finish', 0, '[]', 'A1')")
    pid = conn.execute("SELECT id FROM prints").fetchone()["id"]
told, web = [], Client(main.app)
api.broadcast = lambda msg: told.append((msg["type"], spool(s)["remain_pct"]))
r = web.put(f"/api/prints/{pid}/usage", json={"rows": [{"spool_id": s, "grams": 100}]})
ok("amounts entered: the pages are told, with the new rest", r.status_code == 200 and spool(s)["remain_pct"] == 40 and told == [("changed", 40)], (told, spool(s)["remain_pct"], r.json()))
for name, call in (("removed", lambda: web.delete(f"/api/prints/{pid}")), ("brought back", lambda: web.post(f"/api/prints/{pid}/restore", json={}))):
    told.clear()
    ok(f"a print {name}: the same", call().status_code == 200 and [t[0] for t in told] == ["changed"], told)
done()
