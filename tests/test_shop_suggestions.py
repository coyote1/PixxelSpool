"""Pages: colors that ran out or run low can be put on the shopping list where they are suggested (an order is recorded from it),
and a line that is no longer sold still counts as one the user has while a spool of it is there."""
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
from filament_tool import actions, db, queries

js = Path(ROOT) / "filament_tool" / "static" / "js"
orders, catalog = ((js / f).read_text(encoding="utf-8") for f in ("orders.js", "catalog.js"))
ok("used up: with a +", 'chipP(p, "", false, free(p.id))' in orders)
ok("almost empty: with a +, for the color and not the spool", "chipP({ ...p, id: p.product_id }" in orders and "false, free(p.product_id))" in orders)
with db.session() as c:
    p = c.execute("SELECT p.id, p.line_id, l.name FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = 'PETG HF' LIMIT 1").fetchone()
    c.execute("UPDATE products SET discontinued = 1 WHERE line_id = ?", (p["line_id"],))
    actions.add_manual(c, p["id"])
    line = next(x for x in queries.catalog(c) if x["line"] == p["name"])
ok("nothing of it counts any more", line["owned"] == line["total"] == 0, (line["owned"], line["total"]))
ok("but the spool is there, and the page goes by that", any(x["owned"] for x in line["products"]) and "l.products.some((p) => p.owned)" in catalog and "onlyOwned || mine(l)" in catalog)
done()
