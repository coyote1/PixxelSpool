"""Drying by hand proposes what suits everything in the AMS, as a planned print does: with ABS and PLA together the 45 °C of PLA."""
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
from filament_tool import bambu

p = {"fun2": "20", "ams": {"ams": [{"id": "0", "info": "1003", "dry_time": 0, "dry_setting": {"dry_temperature": 0}, "tray": []}]}}
plan = bambu.dry_plan(p, 0, ["ABS", "PLA"])
ok("a planned print: the temperature of PLA", (plan["temp"], plan["filament"]) == (45, "PLA"), plan)
js = (Path(ROOT) / "filament_tool" / "static" / "js" / "ams.js").read_text(encoding="utf-8")
box = js[js.index("async function dryDialog"):js.index("function openCtl")]
ok("the window: the least heat first", "pre[a][ht ? 1 : 0] - pre[b][ht ? 1 : 0]), mat = inside[0]" in box)
ok("and it says so when somebody chooses more", "data-drywarn" in box and "oninput = warn" in box)
done()
