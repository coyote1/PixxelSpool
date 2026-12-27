"""Drying by hand, "gentle": less hot than normal and longer, within what the AMS can, and it still counts as dried."""
from helper import begin, done, ok
from filament_tool import bambu

begin()
for ht in (False, True):
    for m in [*bambu.DRY_PRESETS, "PLA-CF", "PAHT-CF", "something else"]:
        p, g, name = bambu.dry_preset(m, ht), bambu.dry_gentle(m, ht), f"{m} {'AMS HT' if ht else 'AMS 2 Pro'}"
        ok(name + ": less hot and longer, or as it is at the lowest temperature", g["temp"] < p["temp"] and g["hours"] > p["hours"]
           or g == p and p["temp"] == bambu.DRY_LOW, (p, g))
        ok(name + ": the AMS can do it", bambu.DRY_LOW <= g["temp"] <= bambu.DRY_MAX[ht] and 1 <= g["hours"] <= 24, g)
        ok(name + ": counts as dried", bambu.dried(m, ht, g["temp"], g["hours"] * 60), g)
ok("AMS HT: as an AMS 2 Pro does it", (bambu.dry_gentle("ABS", True)["temp"], bambu.dry_gentle("ABS", True)["hours"]) == (65, 12), bambu.dry_gentle("ABS", True))
ok("AMS 2 Pro", (bambu.dry_gentle("PETG", False)["temp"], bambu.dry_gentle("PETG", False)["hours"]) == (60, 18), bambu.dry_gentle("PETG", False))
c = bambu._ctl_view({}, {}, {}, "H2C")
ok("the page gets both", c["dry"]["ABS"] == (65, 80, 12, 8) and c["gentle"]["ABS"] == [60, 65, 18, 12] and c["gentle"].keys() == c["dry"].keys(), c)
done()
