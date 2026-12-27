"""A print that failed before it took anything from a slot without a spool: its cost is known all the same."""
from helper import PLA, begin, done, ok

begin()
from filament_tool import actions, db, stats

with db.session(write=True) as c:
    s = actions.add_manual(c, c.execute(PLA).fetchone()[0], True, 20.0)["id"]
    net = stats._net(dict(c.execute(stats.SPOOL_SELECT + " WHERE s.id = ?", (s,)).fetchone()))

    def cost(task, grams, progress):
        stats.record_print(c, task, task, "failed", [{"spool_id": s, "slot": "A1", "grams": 200}, {"spool_id": None, "slot": "A2", "grams": grams}], progress)
        return c.execute("SELECT cost FROM prints WHERE task = ?", (task,)).fetchone()[0]

    got = cost("early", 0.5, 5)
    ok("nothing taken from the unknown spool: the cost of the other", got == round(10 * 20 / net, 2), got)
    ok("something taken from it: not known", cost("later", 50, 50) is None)
    ok("amount of it not known: not known either", cost("unread", None, 50) is None)
done()
