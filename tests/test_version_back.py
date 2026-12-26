"""Back to the version before for a while (1.4.1) and spools deleted there: it knows nothing of what 1.5 keeps about a spool. The
next new spool gets the same number and must not have the sticker, the weights and the factor of the deleted one."""
from helper import begin, done, ok
from filament_tool import db

begin()
db.init()
with db.session(write=True) as c:
    pid = c.execute("SELECT id FROM products LIMIT 1").fetchone()[0]
    for n in (1, 2):
        c.execute("INSERT INTO spools (id, product_id) VALUES (?, ?)", (n, pid))
        c.execute("INSERT INTO weighings (spool_id, g, src) VALUES (?, 500, 'hand')", (n,))
        c.execute("INSERT INTO yields (spool_id, data) VALUES (?, '[[1.1, 300]]')", (n,))
        c.execute("INSERT INTO stickers (uid, spool_id) VALUES (?, ?)", (f"04A{n}", n))
    c.execute("INSERT INTO stickers (uid, product_id) VALUES ('04B', ?)", (pid,))
with db.session(write=True) as c:
    c.execute("DELETE FROM spools WHERE id = 2")         # what 1.4.1 does
    left = {t: [r[0] for r in c.execute(f"SELECT spool_id FROM {t} WHERE spool_id IS NOT NULL")] for t in ("weighings", "yields", "stickers")}
ok("only what belongs to the other spool", left == {"weighings": [1], "yields": [1], "stickers": [1]}, left)
with db.session() as c:
    ok("the sticker of a color sample stays", c.execute("SELECT 1 FROM stickers WHERE uid = '04B'").fetchone())

done()
