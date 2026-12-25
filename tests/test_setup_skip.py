"""The setup: a step that is left out ("Skip") must not check or save what stands in it, or nobody without Home Assistant gets past it."""
import re
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
s = (Path(ROOT) / "filament_tool" / "static" / "js" / "wizard.js").read_text(encoding="utf-8")
ok("the button says that the step is left out", "wizGo(1, skip)" in s)
ok("it is passed on", re.search(r"function wizGo\(d, skip\)", s) and "wizStep(d, skip)" in s and re.search(r"function wizStep\(d, skip\)", s))
ok("a step left out is not checked", re.search(r"d > 0 && !skip && st\.check", s))
done()
