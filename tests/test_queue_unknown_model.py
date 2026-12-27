"""A printer of a model PixxelSpool does not know: "Start next print" (a button, Home Assistant) sends it no file sliced for a named model
unless somebody chose that printer for it. The G-code of another model could drive its head into something."""
import json

import plans
from helper import done, ok, print_file, unit
from filament_tool import archive, bambu, db, printqueue
from filament_tool.api import queue
from filament_tool.logic import InventoryError

MODEL = {"p1": "H2C", "p2": ""}
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": pid, "on": True}
bambu.model_name = lambda s: MODEL.get(s, "")
bambu.name_of = lambda p: p


def file(name, model):
    more = {"Metadata/project_settings.config": json.dumps({"printer_model": model})} if model else {}
    return archive.keep(print_file([(1, "PLA", "00AE42", 5)], files=more).getvalue(), name + ".gcode.3mf")


def case(sha, printer=None, pids=("p2",), h2c_busy=False):
    """(what the button says, how many prints each printer was sent, the entry)"""
    plans.fresh()
    ts = [plans.machine(pid, ams={**unit(plans.tray(), bits="1"), "ams_exist_bits": "1"}, **({"gcode_state": "RUNNING"} if h2c_busy and pid == "p1" else {})) for pid in pids]
    with db.session(write=True) as c:
        printqueue.add(c, sha, 1, printer, 1, None)
    e = queue.view()["entries"][0]
    try:
        said = queue.start_next(pids[-1])
    except InventoryError as x:
        said = str(x)
    return said, [len(t.sent) for t in ts], e


named, plain = file("Named", "Bambu Lab H2C"), file("Plain", "")
ok("the file names its model", archive.meta(named)["model"] == "Bambu Lab H2C" and not archive.meta(plain)["model"])
said, sent, e = case(named)
ok("nothing starts by itself", sent == [0] and said == queue.HOLD[2], (said, sent))
ok("the queue says why, a person can start it", (e.get("ready"), e.get("held"), e["why"]) == (None, "p2", queue.HOLD[2]), e)
said, sent, e = case(named, pids=("p1", "p2"), h2c_busy=True)
ok("nor while the right printer is busy", sent == [0, 0], (said, sent))
said, sent, e = case(named, pids=("p2", "p1"))
ok("it does not take the print from the right one that is free", sent == [0, 1] and e["ready"] == "p1", (said, sent, e))
said, sent, e = case(named, printer="p2")
ok("somebody chose this printer for it", sent == [1], (said, sent))
said, sent, e = case(plain)
ok("a file without a model: as before", sent == [1], (said, sent))
said, sent, e = case(named, pids=("p1",))
ok("the model of the file: as before", sent == [1], (said, sent))
done()
