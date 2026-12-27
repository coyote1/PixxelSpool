"""A spool marked as empty by mistake, open on two screens, "Undo" on both: it is back once, the history has no "R1 -> R1"."""
from helper import begin, done, new_spool, ok, spool

begin()
from filament_tool import actions, db

s = new_spool(remain_pct=92)
with db.session(write=True) as c:
    c.execute("UPDATE spools SET slot_id = 'S-1-1', in_cabinet = 1, status = 'stored' WHERE id = ?", (s,))
    slot = "S-1-1"
    before = actions.mark_empty(c, s)["freed_slot"]
moved = []
for _ in range(2):
    with db.session(write=True) as c:
        actions.move(c, s, slot)
    with db.session() as c:
        moved.append([r["detail"] for r in c.execute("SELECT detail FROM events WHERE spool_id = ? AND action = 'moved'", (s,))])
ok("back in its slot", before == slot and (spool(s)["status"], spool(s)["slot_id"]) == ("stored", slot), spool(s))
ok("told once", moved == [["hand -> S-1-1"]] * 2, moved)
with db.session(write=True) as c:
    actions.move(c, s, "S-1-2")
with db.session() as c:
    last = c.execute("SELECT detail FROM events WHERE action = 'moved' ORDER BY id DESC LIMIT 1").fetchone()[0]
ok("a real move is told", last == "S-1-1 -> S-1-2", last)
done()
