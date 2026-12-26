"""Pixel clock: running, paused and finished prints of several printers."""
from types import SimpleNamespace
from helper import begin, done
from filament_tool import bambu, clocks, db

begin()
PRINTERS = {}
clocks.get_printers = lambda: PRINTERS
clocks._ha_room = lambda: {}
reader = {"id": "c1"}
cfg = {**clocks.config(reader)}
clocks.config = lambda x: cfg


def printer(state, pct=20, left=60):
    return SimpleNamespace(state={"status": "connected", "job": {"state": state, "progress": pct, "remaining_min": left,
                                                                 "name": "x"}, "trays": [{"active": True, "color": "FF0000FF"}]},
                           total_min=80)


def step(**k):
    PRINTERS.clear()
    PRINTERS.update({now: printer(*b) for now, b in k.items()})
    clocks._look_printers([reader])
    now = clocks.answer(reader)
    return now


now = step(p1=("running",))
assert now["print"]["pct"] == 20 and not now["show"]
now = step(p1=("pause",))
assert now["print"] is None and now["show"]["t"] == clocks.word("pause") and now["show"]["c"]
if now["lights"]:
    assert now["lights"][0] is False
clocks._drop("c1", lambda m: True)
now = step(p1=("pause",))
assert now["print"] is None and not now["show"]
now = step(p1=("pause",), p2=("running", 55))
assert now["print"]["pct"] == 55
now = step(p1=("running", 21), p2=("pause", 55))
assert now["print"]["pct"] == 21
clocks._drop("c1", lambda m: True)
now = step(p1=("finish", 100, 0), p2=("pause", 55))
assert now["print"] is None and now["show"]["k"] == "done"

# two short prints one after the other: the second one waits for its own grams, not those of the one before
clocks._drop("c1", lambda m: True)
cfg["done_show"] = ["name", "grams"]
bambu.name_of = lambda pid: "A1"


def book(task, g):
    with db.session() as conn:
        conn.execute("INSERT INTO prints (task, name, state, grams, printer) VALUES (?, 'x', 'finish', ?, 'A1')", (task, g))


def ends(task):
    for st in ("running", "finish"):
        PRINTERS.update(p1=printer(st))
        PRINTERS["p1"].state["job"]["task"] = task
        clocks._look_printers([reader])


def grams():
    clocks._fill_done([reader])
    return [m["t"] for m in clocks.answer(reader)["show"]["more"] if m["k"] == "spool"]


book("100", 12)
for task, key in (("101", "101"), ("local::x", "local::x@2026-12-26 10:00:00")):
    clocks._drop("c1", lambda m: True)
    ends(task)
    assert grams() == [], "of the print before"
    book(key, 34)
    assert grams() == ["34"], "its own"

done()
