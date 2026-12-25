"""Adding a spool by hand: the suggested price that arrives late does not wipe the one typed meanwhile."""
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
js = (Path(ROOT) / "filament_tool" / "static" / "js" / "manual.js").read_text(encoding="utf-8")
box = js[js.index("async function manPrefill"):js.index('$("#manAdd").onclick')]
ok("what was typed meanwhile stays", "inp.value !== was" in box and box.index("inp.value !== was") < box.index("inp.value = r.price"))
ok("an answer for another color is dropped", '$("#manColor").value !== pid' in box)
done()
