"""A spool without a chip in the AMS: a spool of another brand ("eSun PLA+") counts as its material, so the closest color comes first.
A second spool of a color without a reserve: the message says what to do."""
from helper import begin, done, ok

begin()
from filament_tool import actions, amsmatch, db
from filament_tool.logic import InventoryError

with db.session() as c:
    pid = lambda line, no: c.execute("SELECT p.id FROM products p JOIN lines l ON l.id = p.line_id WHERE l.name = ? AND p.bambu_no = ?", (line, no)).fetchone()["id"]
    c.execute("INSERT INTO lines (name) VALUES ('eSun PLA+')")
    lid = c.execute("SELECT id FROM lines WHERE name = 'eSun PLA+'").fetchone()["id"]
    c.execute("INSERT INTO products (line_id, color_name, hex) VALUES (?, 'Green', '#00AE42')", (lid,))
    own = c.execute("SELECT id FROM products WHERE line_id = ?", (lid,)).fetchone()["id"]
    red = actions.add_manual(c, pid("PLA Basic", "10200"))
    green = actions.add_manual(c, own)
    tray = {"type": "PLA", "color": "#00AE42FF", "filament_id": "GFL99"}
    got = amsmatch.assign_candidates(c, tray)
    ok("the green spool of the other brand is the first one", got[0]["id"] == green["id"] and got[0]["same"], [(x["line"], x["same"]) for x in got])
    ok("PETG in the slot: neither is the same material", not any(x["same"] for x in amsmatch.assign_candidates(c, {**tray, "type": "PETG"})))
    c.execute("DELETE FROM slots WHERE kind = 'overflow'")
    try:
        actions.add_manual(c, red["product_id"]); msg = ""
    except InventoryError as e:
        msg = str(e)
    ok("no reserve: it says where to go", "storage settings" in msg, msg)
done()
