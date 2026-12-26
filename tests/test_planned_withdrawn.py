"""A planned print whose file is on its way to the printer (that can take minutes) when somebody removes its time, moves it or gives it
to another printer: it does not start, and the entry stays as it was changed."""
from helper import Queue, done, notes, ok, time
from filament_tool import planned, printerfiles

rig = Queue()
row = lambda q: (rig.sql("SELECT start_at, printer, done FROM queue WHERE id=?", q) or [None])[0]


def due(during, copies: int = 1):
    """The time of a planned print comes, during(entry) happens while its file is sent."""
    rig.reset()
    q = rig.plan(rig.add(copies))
    rig.due(q)
    printerfiles.upload_print_file = lambda *a, **k: during(q) and "" or "/cache/x.gcode.3mf"
    rig.look()
    printerfiles.upload_print_file = lambda *a, **k: "/cache/x.gcode.3mf"
    return q


q = due(lambda q: rig.change(q, start_at=None))
ok("its time was removed: it does not start", not rig.sent and row(q) == (None, "p2", 0) and not notes(), (rig.sent, row(q), notes()))
ok("... and can be started by hand", rig.entry(q)["ready"] == "p2" and not planned._sent and not rig.sql("SELECT * FROM queue_try"), rig.entry(q))
later = time.time() + 7200
q = due(lambda q: rig.change(q, start_at=later, on="p2", clear=True))
ok("moved by two hours: it starts then, not now", not rig.sent and row(q) == (later, "p2", 0) and not notes(), (rig.sent, row(q), notes()))
rig.change(q, clear=True)
rig.due(q)
rig.look()
ok("... and it does", len(rig.sent) == 1 and row(q) is None, (rig.sent, row(q), notes()))
q = due(lambda q: rig.change(q, printer=None))
ok("no longer for this printer: it does not start there", not rig.sent and row(q) == (None, None, 0), (rig.sent, row(q)))
q = due(lambda q: rig.change(q, printer="p2", copies=3))
ok("something else changed: it starts", len(rig.sent) == 1 and row(q) == (None, "p2", 1), (rig.sent, row(q)))
q = due(lambda q: 1, 2)
rig.change(q, start_at=later, on="p2", clear=False)
ok("moved once it was sent: that one prints, the next copy is planned", len(rig.sent) == 1 and row(q) == (later, "p2", 1), (rig.sent, row(q)))
done()
