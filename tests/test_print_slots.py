"""Which slot a filament of the file prints from: AMS, AMS HT and external spools, as the printers number them."""
from helper import begin, clear, done, new_spool, ok, printer, prints, spool, step, tray, unit, used, watcher
from helper import print_file, put_in
from filament_tool import bambu, hms, printerfiles

begin()


def weights(filaments, mapping, **k):
    printerfiles.download_print_file = lambda *a, **kw: print_file(filaments)
    return printerfiles.job_weights({}, "x", 1, mapping, **k)


RED = [(1, "PLA", "FF0000", 50)]
OUTSIDE = {"print": {"vt_tray": tray(254), "ams": {"ams": []}}}
ok("holder", [t["name"] for t in bambu.ha_trays(OUTSIDE)] == ["External spool"]
   and [t["name"] for t in bambu.ha_trays({"print": {"vt_tray": tray(255)}})] == ["External spool 2"])
for v, want in ((0, "AMS 1 · Slot 1"), (3, "AMS 1 · Slot 4"), (128, "AMS HT 1"), (254, "External spool"), (255, "External spool 2"),
                (258, "AMS 2 · Slot 3"), (32768, "AMS HT 1"), (65024, "External spool"), (65279, ""), (65280, "External spool 2"),
                (65535, "")):
    ok(f"number {v}", bambu._map_name(v) == want, bambu._map_name(v))
for m, want in (([254], {"External spool": 50}), ([65024], {"External spool": 50}), ([65280], {"External spool 2": 50}), ([-1], {}),
                ([65535], {}), ([], {"External spool": 50}), ([128], {"AMS HT 1": 50}), ([32768], {"AMS HT 1": 50}),
                ([129], {"AMS HT 2": 50}), ([258], {"AMS 2 · Slot 3": 50})):
    got = weights(RED, m, loaded=bambu.trays(OUTSIDE), used={"External spool"})
    ok(f"mapping {m}", got == want, got)
got = weights([(2, "PLA", "FF0000", 5), (4, "PLA", "00FF00", 7)], [-1, 3, -1, 128])
ok("the plate uses filaments 2 and 4", got == {"AMS 1 · Slot 4": 5, "AMS HT 1": 7}, got)
got = weights([(1, "PLA", "FF0000", 5), (2, "PLA", "00FF00", 7)], [2, 2])
ok("two filaments from one slot", got == {"AMS 1 · Slot 3": 12}, got)


def run(p, w, mapping, *reports):
    step(p, w, gcode_state="PREPARE", mc_percent=0, subtask_id="5", subtask_name="x", mapping=mapping)
    for r in reports or ({"mc_percent": 50},):
        step(p, w, **{"gcode_state": "RUNNING", **r})
    step(p, w, gcode_state="FINISH", mc_percent=100)


# the whole way
clear()
p, w = printer(weights=weights(RED, [254])), watcher()
s = new_spool(remain_pct=100)
step(p, w, gcode_state="IDLE", vt_tray=tray(254), ams={"ams": []})
put_in("External spool", s)
run(p, w, [254])
ok("printed from the holder", used(prints()[0]) == [(s, 50)] and spool(s)["remain_pct"] == 95, prints())
clear()
p, w = printer(weights=weights([(1, "PLA", "FF0000", 50), (2, "PLA", "FF0000", 100)], [32768, 65280])), watcher()
a, b = new_spool(remain_pct=100), new_spool(remain_pct=100)
step(p, w, gcode_state="IDLE", vir_slot=[tray(254), tray(255)], ams=unit(tray(0), uid=128))
put_in("AMS HT 1", a)
put_in("External spool 2", b)
run(p, w, [32768, 65280])
ok("H2: AMS HT and the second holder", sorted(used(prints()[0])) == [(a, 50), (b, 100)]
   and (spool(a)["remain_pct"], spool(b)["remain_pct"]) == (95, 90), prints())

# used up in the middle, the AMS goes on with slot 2
OUT = {"attr": 0x07002000, "code": 0x00030002}
ok("the printer's message", list(hms.ran_out([OUT]).values()) == [(0, 0, True)], hms.ran_out([OUT]))


def two(first, now):
    return {**unit(tray(0) if first else {"id": "0"}, tray(1), {"id": "2"}, {"id": "3"}, bits="3" if first else "2"),
            "tray_now": str(now)}


clear()
p, w = printer(weights={"AMS 1 · Slot 1": 200}), watcher()
a, b = new_spool(remain_pct=20), new_spool(remain_pct=100)
step(p, w, gcode_state="IDLE", ams=two(True, 255))
put_in("AMS 1 · Slot 1", a)
put_in("AMS 1 · Slot 2", b)
run(p, w, [0], {"mc_percent": 5, "ams": two(True, 0)}, {"mc_percent": 20, "hms": [OUT], "ams": two(False, 1)},
    {"mc_percent": 60, "hms": []})
ok("ran out: each its part", used(prints()[0]) == [(a, 40), (b, 160)] and (spool(a)["remain_pct"], spool(b)["remain_pct"]) == (16,
        84), (prints(), spool(a), spool(b)))

done()
