"""Which spools count as dried after a drying in the AMS, and what the notice says."""
import time
from helper import begin, done, ok
from filament_tool import amsdry, db
from filament_tool.watcher import Watcher

begin()

conn = db.connect()


def spool(mat, slot, pid="p1"):
    r = conn.execute("SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name LIKE ? LIMIT 1",
                     (mat + "%",)).fetchone()
    return conn.execute("INSERT INTO spools (product_id,status,ams_slot,printer_id,opened_at) VALUES (?,'in_use',?,?,'2026-01-01')",
                        (r[0], slot, pid)).lastrowid


conn.execute("UPDATE spools SET ams_slot=NULL,printer_id=NULL")
a, b, other_ams, d, e = spool("PLA", "AMS 1 · Slot 1"), spool("PETG", "AMS 1 · Slot 2"), spool("PLA",
        "AMS 11 · Slot 1"), spool("PLA", "AMS 1 · Slot 3", "p2"), spool("PETG", "AMS HT 1")
conn.commit()
w = amsdry.Watch(lambda k: None, lambda e: None)
now = [1_790_000_000.0]


def unit(i, left, temp):
    return {"id": str(i), "info": "1003", "dry_time": left, "dry_setting": {"dry_temperature": temp, "dry_duration": 12,
            "dry_filament": "X"}, "tray": []}


def go(mins, units, step=60):
    for _ in range(int(mins * 60 / step)):
        now[0] += step
        w.look(conn, "p1", "H2C", {"ams": {"ams": units}}, False, now[0])


dried = lambda i: conn.execute("SELECT dried_at FROM spools WHERE id=?", (i,)).fetchone()[0]
go(2, [unit(0, 0, 0)])
go(500, [unit(0, 700, 45)])
ok("none yet", dried(a) is None)
go(1, [unit(0, 0, 0)])
day = time.strftime("%Y-%m-%d", time.localtime(now[0]))
ok("PLA dried", dried(a) == day, dried(a))
ok("PETG not at 45", dried(b) is None)
ok("others not", dried(other_ams) is None and dried(d) is None and dried(e) is None)
told = w.take()
ok("told", len(told) == 1 and [s["id"] for s in told[0]["dried"]] == [a] and [s["id"] for s in told[0]["not"]] == [b]
   and not w.take(), told)
ok("log", conn.execute("SELECT action,detail FROM events WHERE spool_id=? ORDER BY id DESC", (a,)).fetchone()[:] == ("dried",
        "AMS 1"))
conn.execute("UPDATE spools SET dried_at=NULL")
go(3, [unit(0, 700, 65)])
f = spool("PETG", "AMS 1 · Slot 4")
go(20, [unit(0, 700, 65)])
h = spool("PETG", "AMS 1 · Slot 3")
conn.execute("UPDATE spools SET ams_slot=NULL WHERE id=?", (b,))
go(480, [unit(0, 700, 65)])
go(1, [unit(0, 0, 0)])
ok("put in at the start counts, later not, taken out not", dried(f) and dried(h) is None and dried(b) is None,
   (dried(f), dried(h), dried(b)))
w.take()
conn.execute("UPDATE spools SET dried_at=NULL")
go(500, [unit(0, 0, 0), unit(128, 700, 65)])
go(1, [unit(0, 0, 0), unit(128, 0, 0)])
ok("HT", dried(e) and dried(a) is None)
conn.execute("UPDATE spools SET dried_at=NULL")
go(60, [unit(0, 700, 45)])
go(1, [unit(0, 0, 0)])
ok("too short", dried(a) is None)
conn.commit()


class N(Watcher):
    def __init__(s):
        s._dry = w


n = N()
n._dried()
r = conn.execute("SELECT title,args,link FROM notices ORDER BY id").fetchall()
ok("notices", len(r) == 2 and r[0][0] == "Drying finished in {0}. Dried: {1}"
   and r[1][0].startswith("Drying finished in {0}. Too short"), [tuple(x) for x in r])

# after a restart it goes on
go(200, [unit(0, 700, 45)])
w = amsdry.Watch(lambda k: None, lambda e: None)
go(300, [unit(0, 400, 45)])
go(1, [unit(0, 0, 0)])
ok("restart in the middle", dried(a) is not None)

done()
