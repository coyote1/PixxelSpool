"""A new spool with the number of a deleted one: it is told to run low, and an old message does not open it."""
from helper import begin, done, new_spool, ok
from filament_tool import db, notices, scanning

begin()


def told(sid):
    return notices.add("stock", f"low:{sid}", "Spool almost empty: {0} ({1} %), no spare in storage", ["PLA", 5], "warn", f"spool:{sid}", push_too=False)


a, b = new_spool(), new_spool()
notices.add("removed", f"ret:{b}:2026-12-01", "Not put back yet: {0} belongs on slot {1}", ["PLA", "S-1-1"], "info", f"spool:{b}", push_too=False)
told(a), told(b)
ok("told once per spool", not told(a) and not told(b))
with db.session(write=True) as conn:
    conn.execute("DELETE FROM events WHERE spool_id = ?", (b,))
    conn.execute("DELETE FROM spools WHERE id = ?", (b,))
    links = [r["link"] for r in conn.execute("SELECT link FROM notices WHERE key LIKE 'ret:%'")]
ok("the message stays but opens nothing", links == [""], links)
ok("the number is used again", new_spool() == b)
ok("the new spool is told", told(b))
ok("the other one is not told again", not told(a))
with db.session() as conn:
    scanning.reset_storage(conn)
ok("after a reset too", new_spool() == a and told(a))
# left over from before the trigger existed: gone with the next start
with db.session() as conn:
    conn.execute("INSERT INTO notices (kind, key, title) VALUES ('stock', 'low:999', 'x')")
db.init()
ok("leftovers go with the next start", not notices.known("low:999") and notices.known(f"low:{a}"))
done()
