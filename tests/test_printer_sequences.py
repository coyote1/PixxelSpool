"""Reports in an order nobody expects: the same file once more while nobody looked, a restart in the middle, two spools empty in one
print, a percentage that is still that of the print before. Every gram is booked once, on the right spool, or the bell says so."""
import time
from helper import Clock, begin, clear, done, new_spool, notes, ok, printer, prints, put_in, spool, step, tray, unit, used, watcher
from filament_tool import bambu, watcher as watching

begin()
UNSEEN = "PixxelSpool did not see how {0} ended, so it is not booked. Please check what is left on your spools."
unseen = lambda: sum(n[0] == UNSEEN for n in notes())
E = [{"id": "1"}, {"id": "2"}, {"id": "3"}]
ONE = unit(tray(0), *E, bits="1")
FILE = dict(subtask_name="Vase", gcode_file="Vase.3mf", plate_idx=1, mapping=[0])
LAN, CLOUD = dict(subtask_id="0", task_id="0", job_id="7", **FILE), dict(subtask_id="5", task_id="5", **FILE)
S1, S2, S3 = (f"AMS 1 · Slot {i}" for i in (1, 2, 3))
watching.time = bambu.time = clock = Clock(running=True)


def start(job, weights=None):
    clear()
    p, w = printer(weights=weights or {S1: 100}), watcher()
    s = new_spool(remain_pct=100, weighed=1)
    step(p, w, gcode_state="IDLE", ams=ONE)
    put_in(S1, s)
    p._map_at = clock.time()        # said just now, as when it comes over MQTT
    step(p, w, gcode_state="PREPARE", mc_percent=0, **job)
    return p, w, s

# ------------------------------------------------------------ the same file runs once more, the end of the first one was not seen
NEXT = dict(subtask_id="6", task_id="6", **FILE)
for how in ("off", "gap"):
    for what, job, after, far, want in (("the same file again, without an id", LAN, LAN, 10, 1), ("... with an id of its own, further than the first", CLOUD, NEXT, 80, 1),
                                        ("the same print goes on", LAN, LAN, 80, 0), ("... it has an id", CLOUD, CLOUD, 80, 0), ("... one percent back", LAN, LAN, 59, 0)):
        p, w, s = start(job)
        step(p, w, gcode_state="RUNNING", mc_percent=60)
        clock.go(3600)
        if how == "off":
            p, w = printer(weights={S1: 100}), watcher()
        step(p, w, gcode_state="RUNNING", mc_percent=far, ams=ONE, **after)
        step(p, w, gcode_state="RUNNING", mc_percent=far + 5)
        step(p, w, gcode_state="FINISH", mc_percent=100)
        ok(f"{how}: {what}", unseen() == want and [used(x) for x in prints()] == [[(s, 100)]] and spool(s)["remain_pct"] == 90, (notes(), prints(), spool(s)))
p, w, s = start(LAN)
step(p, w, gcode_state="RUNNING", mc_percent=60)
step(p, w, gcode_state="RUNNING", mc_percent=20)
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("the percentage jumps back while the printer is there: one print", not unseen() and len(prints()) == 1 and spool(s)["remain_pct"] == 90, (notes(), prints()))

# ------------------------------------------------------------ the percentage of the print before is still there while the next one prepares
for before in (100, 40):
    p, w, s = start(CLOUD)
    step(p, w, gcode_state="RUNNING", mc_percent=40)
    step(p, w, gcode_state="FINISH" if before == 100 else "FAILED", mc_percent=before)
    rest = spool(s)["remain_pct"]
    clock.go(600)
    step(p, w, gcode_state="PREPARE", subtask_id="8", task_id="8", subtask_name="Box")
    ok(f"it prepares: 0 %, not {before} %", bambu.job(p.snapshot())["progress"] == 0)
    step(p, w, gcode_state="FAILED")
    ok(f"stopped before it began ({before} %): nothing booked", spool(s)["remain_pct"] == rest and not sum(g or 0 for x in prints()[1:] for _, g in used(x)), (rest, spool(s), prints()))
p, w, s = start(CLOUD)
step(p, w, gcode_state="RUNNING", mc_percent=40)
step(p, w, gcode_state="FAILED", mc_percent=0)
ok("some say 0 % once they have stopped: what was printed is booked", spool(s)["remain_pct"] == 96, spool(s))

# ------------------------------------------------------------ the A1 says only at the start from which slots it prints
TWO = unit(tray(0), tray(1), *E[1:], bits="3")
A1 = {k: v for k, v in CLOUD.items() if k != "mapping"}
for what, after, far, want in (("the same print", A1, 60, [1, 0]), ("it is over", A1, 100, [1, 0]), ("the next print", {**A1, "subtask_id": "6", "task_id": "6"}, 60, [])):
    p, w, s = start({**A1, "ams_mapping": [1, 0]})
    step(p, w, gcode_state="RUNNING", mc_percent=50, ams=TWO)
    p, w = printer(weights={S1: 100}), watcher()
    step(p, w, gcode_state="FINISH" if far == 100 else "RUNNING", mc_percent=far, ams=TWO, **after)
    ok(f"its slots after a restart: {what}", bambu.job(p.snapshot())["mapping"] == want, bambu.job(p.snapshot())["mapping"])
    step(p, w, gcode_state="FINISH", mc_percent=100)
    step(p, w, gcode_state="PREPARE", mc_percent=0, **{**A1, "subtask_id": "9", "task_id": "9"})
    ok("... and not for the next print", not bambu.job(p.snapshot())["mapping"], bambu.job(p.snapshot())["mapping"])

# ------------------------------------------------------------ two spools run out in one print, and after a restart the printer names the slot it is at now
clear()
a, b, c = (new_spool(remain_pct=100) for _ in range(3))
seg = lambda s, since, **k: {"spool_id": s, "from": since, "at": "2026-01-01 00:00:00", **k}
CHAIN = {S1: [seg(a, 0, out=30, to=S2)], S2: [seg(b, 0, out=60, to=S3)], S3: [seg(c, 0)]}
RING = {S1: [seg(a, 0, out=30, to=S2), seg(c, 40)], S2: [seg(b, 0, out=60, to=S1)]}
for what, seats, slots in (("one after the other", CHAIN, (S1, S2, S3)), ("back to the first slot, refilled", RING, (S1, S2))):
    for slot in slots:
        got = [(r["spool_id"], round(r["grams"])) for r in watching.Watcher._shares([{"slot": slot, "spool_id": None, "grams": 100}], 100, seats)]
        ok(f"{what}: the printer names {slot}", got == [(a, 30), (b, 30), (c, 40)], got)

# ------------------------------------------------------------ the H2C says 100, 99, 100 at the end: a weight from in between holds all of it
p, w, s = start(CLOUD)
step(p, w, gcode_state="RUNNING", mc_percent=67)
step(p, w, gcode_state="RUNNING", mc_percent=100)
clock.go(60)
step(p, w, gcode_state="RUNNING", mc_percent=99)
ok("one percent back: nothing is taken back", [x[1] for x in w._runs[p.pid]["at"]][-1] == 100 and 99 not in [x[1] for x in w._runs[p.pid]["at"]], w._runs[p.pid]["at"])
step(p, w, gcode_state="RUNNING", mc_percent=100)
step(p, w, gcode_state="FINISH", mc_percent=100)
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("... booked once, told once", len(prints()) == 1 and spool(s)["remain_pct"] == 90 and sum(n[0].startswith("Print finished") for n in notes()) == 1, (prints(), notes()))

# ------------------------------------------------------------ it prepares for minutes at 0 % and does not know yet how long it takes
def card(**k):
    from filament_tool import clocks
    p, w, s = start(CLOUD)
    step(p, w, **k)
    j = bambu.job(p.snapshot())
    p.state["job"] = j
    clocks.get_printers = lambda: {p.pid: p}
    clocks._print.clear()
    clocks._look_printers([])
    return j["remaining_min"], clocks._print[p.pid]["left"]


ok("0 minutes left at its start: not known, it does not end now", card(gcode_state="RUNNING", mc_percent=0, layer_num=0, mc_remaining_time=0) == (None, ""))
ok("... also while the 100 % of the print before still stand there", card(gcode_state="PREPARE", mc_percent=100, mc_remaining_time=0) == (None, ""))
ok("a jump to 67 %: the time the printer says", card(gcode_state="RUNNING", mc_percent=67, layer_num=1, mc_remaining_time=20) == (20, "00:20"))
ok("0 minutes left at 100 %: it ends now", card(gcode_state="RUNNING", mc_percent=100, mc_remaining_time=0) == (0, "00:00"))

# ------------------------------------------------------------ the H2C counts its preparation in: 0 % for minutes, then 67 % with the first layer
def h2c(*pcts, jump=67, layer=1):
    p, w, s = start(CLOUD)
    step(p, w, gcode_state="RUNNING", mc_percent=0, layer_num=0, total_layer_num=40)
    step(p, w, mc_percent=jump, layer_num=layer)
    for x in pcts:
        step(p, w, mc_percent=x, layer_num=20)
    return p, w, s


from filament_tool.api import ams as ams_api, control
p, w, s = h2c()
row = ams_api.job_view(p.pid)["rows"][0]
ok("the first layer begins: all of it is still needed", (row["need_g"], row["used_g"]) == (100, 0), row)
step(p, w, gcode_state="FAILED")
ok("stopped in the first layer: next to nothing booked", spool(s)["remain_pct"] == 100 and used(prints()[0]) == [(s, 0)], (spool(s), prints()))
told, tried, control.queue_tried = [], control.queue_tried, lambda pid, printed: told.append(printed)
for name, far, layer, want in (("while it prepares", 8, 0, "Print failed: {0}"), ("at the same percentage, some layers up", 8, 4, "Print not finished: {0}. Weigh the leftovers and enter them? Estimated: {2} g")):
    p, w, s = start(CLOUD)
    step(p, w, gcode_state="RUNNING", mc_percent=0, layer_num=0, total_layer_num=40)
    step(p, w, mc_percent=1, layer_num=min(1, layer))
    step(p, w, mc_percent=far, layer_num=layer)
    told.clear()
    step(p, w, gcode_state="FAILED")
    copies, last = told[:], notes()[-1:]
    p, w, s = start(CLOUD)
    step(p, w, gcode_state="RUNNING", mc_percent=0, layer_num=0, total_layer_num=40)
    step(p, w, mc_percent=1, layer_num=min(1, layer))
    step(p, w, mc_percent=far, layer_num=layer)
    told.clear()
    step(p, w, gcode_state="IDLE")
    ok(f"stopped {name}, the printer only says that it is idle: its copy, too", told == [layer > 0], told)
    ok(f"stopped {name}: its copy in the queue and the message go by what was printed", copies == [layer > 0] and last[0][0] == want, (copies, last))
control.queue_tried = tried
p, w, s = h2c(100 - 33 / 2)
step(p, w, gcode_state="FAILED")
ok("stopped half way: half of it", used(prints()[0]) == [(s, 50)] and spool(s)["remain_pct"] == 95, (spool(s), prints()))
p, w, s = h2c(100 - 33 / 2)
p, w = printer(weights={S1: 100}), watcher()
step(p, w, gcode_state="RUNNING", mc_percent=84, layer_num=20, total_layer_num=40, ams=ONE, **CLOUD)
step(p, w, gcode_state="FAILED")
ok("... also after a restart in between", 50 <= used(prints()[0])[0][1] <= 53, prints())
p, w, s = h2c(80, 99, 100)
step(p, w, gcode_state="FINISH", mc_percent=100)
ok("finished: all of it", used(prints()[0]) == [(s, 100)] and spool(s)["remain_pct"] == 90, prints())
p, w, s = h2c(jump=60, layer=30)
step(p, w, gcode_state="FAILED")
ok("not in the first layer: percent as they are", used(prints()[0]) == [(s, 60)], prints())

# as a real H2C and a real A1 reported it: (percent, layer), the preparation climbs in steps and ends in layer 0
for name, prep in (("H2C", ((0, 0), (6, 0), (67, 0), (68, 0), (71, 1))), ("A1", ((0, 0), (5, 0), (15, 0), (58, 0), (68, 1)))):
    p, w, s = start(CLOUD)
    for x, n in prep[:-1]:
        step(p, w, gcode_state="RUNNING", mc_percent=x, layer_num=n, total_layer_num=7)
    row = ams_api.job_view(p.pid)["rows"][0]
    ok(f"{name}, preparing: all of it is still needed", (row["need_g"], row["used_g"]) == (100, 0), row)
    pre = prep[-2][0]
    step(p, w, mc_percent=prep[-1][0], layer_num=1)
    step(p, w, mc_percent=(100 + pre) / 2, layer_num=4)
    step(p, w, gcode_state="FAILED")
    ok(f"{name}, stopped half way: half of it", used(prints()[0]) == [(s, 50)], prints())
    p, w, s = start(CLOUD)
    for x, n in prep[:-1]:
        step(p, w, gcode_state="RUNNING", mc_percent=x, layer_num=n, total_layer_num=7)
    step(p, w, gcode_state="FAILED")
    ok(f"{name}, stopped before the first layer: nothing", sum(g for _, g in used(prints()[0])) == 0 and spool(s)["remain_pct"] == 100, prints())

watching.time = bambu.time = time
done()
