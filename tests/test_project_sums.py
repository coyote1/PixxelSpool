"""Statistics > Projects: one print without a price makes the cost a minimum instead of hiding it, and a tap shows the prints of exactly this project."""
from helper import begin, done, ok

begin()
from filament_tool import db, stats

with db.session() as c:
    for n, (name, project, cost) in enumerate([("Pawn", "Chess", 2.5), ("Board", "Chess", None), ("Chess clock", "Clocks", 1.0), ("Chess box", None, 1.0)]):
        c.execute("INSERT INTO prints (task, name, state, grams, cost, project) VALUES (?, ?, 'finish', 100, ?, ?)", (f"t{n}", name, cost, project))
    p = {x["name"]: x for x in stats.projects(c)}
    ok("the cost of what has a price, and how many have none", (p["Chess"]["cost"], p["Chess"]["unpriced"]) == (2.5, 1), p["Chess"])
    ok("all with a price", (p["Clocks"]["cost"], p["Clocks"]["unpriced"]) == (1.0, 0), p["Clocks"])
    h = stats.history(c, q='"Chess"')
    ok("in quotes: the prints of the project, the same sum as in the list", (h["count"], h["grams"], h["cost"], h["unpriced"]) == (2, 200, 2.5, 1), h["count"])
    ok("without: everything with that word", stats.history(c, q="chess")["count"] == 4)
    ok("in quotes but no project: searched as typed", stats.history(c, q='"none"')["count"] == 0)
done()
