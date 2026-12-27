"""Two at the same moment: star and tag of a print, two spools for one AMS slot, two prints of one spool. Nothing is lost."""
import threading
from helper import begin, clear, done, new_spool, ok, printer, prints, spool, step, tray, unit, watcher
from filament_tool import db, marks
from filament_tool.watcher import Watcher
from filament_tool.api import ams, control, prints as prints_api

begin()
prints_api.broadcast = ams.broadcast = lambda m: None
control.send_slot = lambda t: None


def together(*fs):
    b = threading.Barrier(len(fs))
    err = []
    def r(f):
        b.wait()
        try:
            f()
        except Exception as e:
            err.append(repr(e)[:90])
    ts = [threading.Thread(target=r, args=(f,)) for f in fs]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return err


with db.session() as c:
    t = marks.add(c, "red")
k = 0
for i in range(60):
    key = f"print:{i+1}"
    together(lambda: prints_api.print_mark(key, {"star": True}), lambda: prints_api.print_mark(key, {"tags": [t]}))
    with db.session() as c:
        k += marks.every(c).get(key) != {"star": True, "tags": [t]}
ok("star and tag", k == 0, f"{k} of 60 wrong")
E4 = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
for name, call in (("two spools tapped for one slot", lambda s, e: ams.spool_into_slot(s, {"entity": e, "printer": "t1"})),
                   ("two spools assigned to one slot", lambda s, e: ams.ams_assign({"spool_id": s, "entity": e, "printer": "t1"}))):
    k = 0
    for i in range(20):
        clear()
        p, w = printer(), watcher()
        a = new_spool(remain_pct=50)
        b = new_spool(remain_pct=50)
        step(p, w, gcode_state="IDLE", ams=unit(tray(0), *E4, bits="1"))
        e = next(x for x in ams.view() if x["name"] == "AMS 1 · Slot 1")["entity"]
        together(lambda: call(a, e), lambda: call(b, e))
        with db.session() as c:
            k += c.execute("SELECT COUNT(*) FROM spools WHERE ams_slot IS NOT NULL").fetchone()[0] != 1
    ok(name, k == 0, f"{k} of 20 wrong")

# two printers end at the same moment, as Watcher books them
k = 0
for i in range(20):
    clear()
    s = new_spool(remain_pct=100, weighed=1)
    W = []
    for q in ("a", "b"):
        W.append(Watcher(lambda: {}, lambda x: "", lambda: None, lambda x,
                                 q=q: {"rows": [{"slot": q, "spool": {"id": s}, "need_g": 100}], "task": q}, lambda: None))
    together(*[lambda w=w, q=q: w._record(q, q + str(i), "x", "finish", 100) for w, q in zip(W, "ab")])
    k += len(prints()) != 2 or spool(s)["remain_pct"] != 80
ok("two prints of one spool", k == 0, f"{k} of 20 wrong")

done()
