"""What stands in brackets behind a slot in the history ("moved | A-1 -> B-2 (rarely used)") is translated in every language."""
import json
import re

from helper import ROOT, done, ok

APP = ROOT / "filament_tool"
lines = [ln for f in APP.rglob("*.py") for ln in f.read_text(encoding="utf-8").splitlines() if "logic.log(" in ln]
notes = {m for ln in lines for m in re.findall(r'\}( \([a-z][^(){}"]*\))"', ln)}
ok("the notes are found in the source", len(notes) >= 4, notes)
for lang in ("de", "es", "fr", "nl"):
    words = json.loads((APP / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
    missing = [n for n in sorted(notes) if not words.get("{0}" + n)]
    ok(f"{lang}: every one of them is translated", not missing, missing)
done()
