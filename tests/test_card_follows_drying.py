"""The card of a spool open on another device: what changes there without touching the spool's own date (dried, in the dryer, its price)
shows on it, too. It went on advising to dry a spool that had just been dried."""
import re
from helper import ROOT, Client, begin, done, new_spool, ok

begin(update_check=False)
from filament_tool import main
from filament_tool.api import spools as api

js = (ROOT / "filament_tool" / "static" / "js" / "news.js").read_text(encoding="utf-8")
keys = re.findall(r'"(\w+)"', re.search(r"const keys = \[(.*?)\];", js[js.index("async function syncPanelSpool"):]).group(1))
s = new_spool(remain_pct=50)
told, web = [], Client(main.app)
api.broadcast = lambda msg: told.append(msg["type"])
for name, path, body in (("in the dryer", "dryer", {"hours": 6}), ("taken out", "dryer", {"hours": 0}), ("dried", "dried", {}), ("a price", "price", {"price": 12.5}),
                         ("weighed", "weigh", {"net_g": 300}), ("taken", "take", {}), ("put back", "return", {}), ("used up", "empty", {})):
    was = web.get(f"/api/spools/{s}").json()
    told.clear()
    r = web.post(f"/api/spools/{s}/{path}", json=body)
    now = web.get(f"/api/spools/{s}").json()
    ok(f"{name}: the pages are told and an open card sees it", r.status_code == 200 and "changed" in told and any(was.get(k) != now.get(k) for k in keys if k != "updated_at"), (r.status_code, told))
done()
