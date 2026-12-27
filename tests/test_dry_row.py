"""The card of a spool says when to dry it. While the drying clock stands there are no days to wait for, so it names none; only
what was due before the spool was stored dry stays due. Every reason the server gives has its words, in all languages."""
import json
import re
from datetime import date, timedelta
from pathlib import Path

from helper import Client, begin, done, new_spool, ok

CONTS = [{"id": "c01", "name": "", "kind": "vacuum", "count": 1, "per": 4}, {"id": "c02", "name": "", "kind": "box", "desiccant": True, "count": 1, "per": 4},
         {"id": "c03", "name": "", "kind": "box", "desiccant": False, "count": 1, "per": 4}]
begin(containers=CONTS)
from filament_tool import db, drying, settings
from filament_tool.main import app

ROOT = Path(__file__).resolve().parent.parent / "filament_tool"
js = (ROOT / "static/js/details.js").read_text(encoding="utf-8")
c = Client(app)


def clock(opened: str, **k) -> dict:
    i = new_spool()
    c.request("PATCH", f"/api/spools/{i}", {"opened_at": opened})
    with db.connect() as conn:
        for f, v in k.items():
            conn.execute(f"UPDATE spools SET {f} = ? WHERE id = ?", (v, i))
        drying.tick_exposure(conn, settings.load())
    return c.get(f"/api/spools/{i}").json()["dry_clock"]


today, long_ago = date.today().isoformat(), (date.today() - timedelta(days=400)).isoformat()
for cont, why in (("c01", "vacuum"), ("c02", "desiccant")):
    d = clock(today, container=cont)
    ok(f"{why}: the clock stands, nothing due", d["rate"] == 0 and d["why"] == why and d["days"] < d["limit"], d)
    d = clock(long_ago, container=cont)
    ok(f"{why}: due before, still due", d["rate"] == 0 and d["days"] >= d["limit"], d)
d = clock(today, container="c03")
ok("without desiccant it goes on at half the speed", d["rate"] == 0.5 and d["why"] == "container", d)
d = clock(long_ago, dryer_until="2099-01-01 00:00:00")
ok("in the dryer: said so, however long it was open", d["why"] == "dryer", d)

# the card
text = re.search(r"^const dryText = .*$", js, re.M).group(0)
ok("in the dryer comes first", text.index('d.why === "dryer"') < text.index("!d.rate") < text.index("dryDue(d)"), text)
ok("standing and not due yet: no days", '!d.rate && Math.floor(d.days) < d.limit ? L("Not needed, stored dry")' in text, text)
words = dict(re.findall(r'(\w+): "([^"]+)"', re.search(r"const DRY_WHY = \{(.*?)\};", js, re.S).group(1)))
rate = re.search(r"def dry_rate.*?(?=\ndef )", Path(drying.__file__).read_text(encoding="utf-8"), re.S).group(0)
reasons = {w for w in ("dryer", "open", "vacuum", "desiccant", "sensor", "container", "humid", "dry_place") if f'"{w}"' in rate}
ok("every reason has its words", reasons - {"dryer", "open"} <= set(words), (reasons, words))
for lang in ("de", "es", "fr", "nl"):
    t = json.loads((ROOT / f"locales/{lang}.json").read_text(encoding="utf-8"))
    ok(f"{lang}: all said", all(t.get(x) for x in [*words.values(), "Dry the filament", "Being dried right now", "Not needed, stored dry"]))
done()
