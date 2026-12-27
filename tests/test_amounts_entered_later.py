"""Grams entered for a print after its spool without a Bambu tag went back into storage: they come off it all the same."""
from helper import done, ok

from filament_tool import actions, amsmatch, db, stats

TRAY = {"name": "AMS 1 · Slot 1", "printer": "p1", "tray_uuid": "", "type": "PLA", "occupied": True}
db.init()
with db.session(write=True) as c:
    a, b = (r["id"] for r in c.execute("SELECT id FROM products WHERE sold_as IS NULL ORDER BY id LIMIT 2"))
    rest = lambda i: c.execute("SELECT remain_pct FROM spools WHERE id = ?", (i,)).fetchone()[0]
    pid = lambda t: c.execute("SELECT id FROM prints WHERE task = ?", (t,)).fetchone()[0]

    def used(product):
        """Printed from in the AMS, then put back."""
        i = actions.add_manual(c, product)["id"]
        amsmatch.assign_ams(c, TRAY, i)
        amsmatch.taken_out(c, i)
        actions.put_back(c, i)
        return i
    s, other = used(a), used(b)
    stats.record_print(c, "t1", "Part", "finish", [], note="file")
    stats.set_usage(c, pid("t1"), [{"spool_id": s, "grams": 200}])
    ok("200 g off the spool", rest(s) == 80, rest(s))
    stats.set_usage(c, pid("t1"), [{"spool_id": s, "grams": 50}])
    ok("corrected to 50 g", rest(s) == 95, rest(s))
    stats.set_usage(c, pid("t1"), [{"spool_id": other, "grams": 50}])
    ok("it was the other one", (rest(s), rest(other)) == (100, 95), (rest(s), rest(other)))
    c.execute("UPDATE spools SET measured_at = datetime('now', 'localtime', '+1 minute') WHERE id = ?", (s,))
    stats.set_usage(c, pid("t1"), [{"spool_id": s, "grams": 50}])
    ok("weighed after the print: its weight has it already", rest(s) == 100, rest(s))
    # a spool with a Bambu tag: the AMS measured it while it was in there
    chip = used(a)
    c.execute("UPDATE spools SET tray_uid = ?, remain_pct = 60 WHERE id = ?", ("A" * 32, chip))
    stats.set_usage(c, pid("t1"), [{"spool_id": chip, "grams": 50}])
    ok("measured by the AMS: not counted off twice", rest(chip) == 60, rest(chip))
done()
