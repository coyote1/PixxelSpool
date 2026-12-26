"""Search: a place typed without the leading zero is found; and the German text on moving spools names the button as it is labeled;
the list of the label page scrolls in itself (with 250 spools the preview was ten screens further down)."""
import json
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
from filament_tool import db, queries

with db.session() as c:
    p = c.execute("SELECT id FROM products LIMIT 1").fetchone()["id"]
    for slot, pos in (("Q-3-04", 4), ("Q-3-14", 14)):
        c.execute("INSERT INTO slots (id, kind, cabinet, row, pos) VALUES (?, 'cabinet', 'QQ', 3, ?)", (slot, pos))
        c.execute("INSERT INTO spools (product_id, slot_id, in_cabinet, status) VALUES (?, ?, 1, 'stored')", (p, slot))
    found = lambda q: [s["slot_id"] for s in queries.search(c, q)["spools"]]
    ok("Q-3-4 finds Q-3-04", found("q-3-4") == ["Q-3-04"], found("q-3-4"))
    ok("Q-3-14 as typed", found("Q-3-14") == ["Q-3-14"])
    ok("no such place", found("Q-3-9") == [])
    ok("a whole page pasted into the field", found("x" * 60000) == [])
de = json.loads((Path(ROOT) / "filament_tool" / "locales" / "de.json").read_text(encoding="utf-8"))
ok("the button in the text", next(v for k, v in de.items() if k.startswith("These spools are not where they belong")).count(f"„{de['Done']}“") == 1)
page = (Path(ROOT) / "filament_tool" / "static" / "labels.html").read_text(encoding="utf-8")
ok("labels: the list has a height of its own and keeps where it was", ".pick .plist { max-height:" in page and "else if (was) box.scrollTop = was" in page)
done()
