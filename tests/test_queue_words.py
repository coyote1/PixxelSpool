"""Inside PixxelSpool the queue does not say "start it in PixxelSpool": its two reasons have words of their own there."""
import re
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
root = Path(ROOT) / "filament_tool"
q = (root / "static" / "js" / "queue.js").read_text(encoding="utf-8")
held = re.findall(r'^  "([^"]+)": \(\) => L\(', q[q.index("const HELD"):q.index("const qWhy")], re.M)
py = "\n".join(f.read_text(encoding="utf-8") for f in root.rglob("*.py"))
said = set(re.findall(r'"([^"\n]*[Ss]tart it in PixxelSpool[^"\n]*)"', py))
ok("every such reason of the server is replaced", said and said <= set(held), sorted(said - set(held)))
ok("none is left over", set(held) <= said, sorted(set(held) - said))
again = (root / "static" / "js" / "printagain.js").read_text(encoding="utf-8")
ok("a price that is not known: at least, not about", '(e.all ? "≈ " : "≥ ")' in again)
done()
