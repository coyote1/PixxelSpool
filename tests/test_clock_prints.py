"""Pixel clock: running, paused and finished prints of several printers."""
from types import SimpleNamespace
from helper import begin, done
from filament_tool import clocks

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

done()
