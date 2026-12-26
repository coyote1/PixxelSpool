"""The amounts of a print corrected at the same moment as something else: every gram comes off its spool once."""
import threading
import time
from helper import begin, clear, done, new_spool, ok, prints, spool
from filament_tool import brands, db, homeassistant, stats
from filament_tool.api import machines, prints as prints_api, spools as spools_api

begin()
prints_api.broadcast = spools_api.broadcast = machines.broadcast = lambda m: None


def together(slow, first, second):
    """second comes while first is at work: slow = (module, name of the function first is in when second starts)."""
    module, name = slow
    real, inside, err = getattr(module, name), threading.Event(), []

    def wait(*a, **k):
        if threading.current_thread().name == "first" and not inside.is_set():
            inside.set()
            time.sleep(.4)
        return real(*a, **k)

    def run(f):
        try:
            f()
        except Exception as e:
            err.append(repr(e)[:90])
    setattr(module, name, wait)
    a = threading.Thread(target=run, args=(first,), name="first")
    b = threading.Thread(target=run, args=(second,), name="second")
    a.start()
    ok("the second comes while the first is at work", inside.wait(5))
    b.start()
    a.join()
    b.join()
    setattr(module, name, real)
    return err


def booked(note=""):
    clear()
    s = new_spool(remain_pct=100, ams_bound=1)
    with db.session(write=True) as c:
        stats.record_print(c, "77|2026-12-01", "x", "finish", [{"spool_id": s, "slot": "AMS 1 · Slot 1", "grams": 100}], note=note)
    return s, prints()[0]["id"]


usage = lambda i, s, g: lambda: prints_api.print_usage(i, {"rows": [{"spool_id": s, "grams": g}]})

# two devices (or a double tap) save the amounts of one print
s, i = booked()
err = together((stats, "_use_bound"), usage(i, s, 300), usage(i, s, 300))
ok("saved twice: taken off once", spool(s)["remain_pct"] == 70 and prints()[0]["grams"] == 300 and not err, (spool(s), prints(), err))

# the print file is read late, in the moment the user enters the amounts
s, i = booked("copy")


def late():
    with db.session(write=True) as c:
        stats.fill_print(c, "77|2026-12-01", [{"spool_id": s, "slot": "AMS 1 · Slot 1", "grams": 200}])


err = together((stats, "_use_bound"), usage(i, s, 300), late)
ok("file read meanwhile: what the user entered counts", spool(s)["remain_pct"] == 70 and prints()[0]["grams"] == 300 and not err, (spool(s), prints(), err))

# the statistics fill in what a print cost, in the moment its amounts are corrected
s, i = booked()
with db.session(write=True) as c:
    c.execute("UPDATE prints SET cost = NULL")
    c.execute("UPDATE spools SET price = 20 WHERE id = ?", (s,))
err = together((stats, "per_gram"), lambda: prints_api.stats_get(frm="", to="", printer=""), usage(i, s, 300))
p = prints()[0]
ok("cost filled in meanwhile: the correction stays", p["grams"] == 300 and [d["grams"] for d in p["detail"]] == [300] and p["cost"] == 6
   and spool(s)["remain_pct"] == 70 and not err, (spool(s), p, err))

# a spool is weighed in the moment the AMS reports
CHIP = "AB" * 16
clear()
s = new_spool(remain_pct=80, tray_uid=CHIP, status="in_use", ams_slot="AMS 1 · Slot 1", printer_id="t1")


def weigh():
    with db.session(write=True) as c:
        brands.weigh(c, s, None, net=500)


from helper import printer, tray, unit, report
p = printer(weights={})
real_direct = machines.direct
report(p, gcode_state="IDLE", ams=unit(tray(0, CHIP, remain=70), {"id": "1"}, {"id": "2"}, {"id": "3"}, bits="1"))
with db.session(write=True) as c:
    c.execute("UPDATE spools SET remain_pct = 80 WHERE id = ?", (s,))
err = together((homeassistant, "settled"), lambda: machines._bambu_changed("t1", {"trays": True}), weigh)
ok("weighed while the AMS reports: the weight stays", spool(s)["weighed"] == 1 and spool(s)["remain_pct"] == 50 and not err, (spool(s), err))

done()
