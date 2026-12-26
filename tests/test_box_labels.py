"""Labels of boxes: "Box 1 · 1 spool", with more of them "Box 1 · 4 spools"."""
from helper import Client, begin, done, ok
from filament_tool import main, settings

begin()
c = Client(main.app)
cabs = settings.load()["cabinets"]


def label(per_row, lang):
    settings.save({"lang": lang})
    one = {**cabs[0], "unit": "box", "rows": 2, "per_row": per_row}
    r = c.post("/api/layout", json={"cabinets": [one, *cabs[1:]]})
    assert r.status_code == 200, r.text[:300]
    return next(i["where"] for i in c.get("/labels?fmt=json").json()["items"] if i["cab"] == one["key"] and not i["res"])


for lang, many, single in (("en", "Box 1 · 4 spools", "Box 1 · 1 spool"), ("fr", "Boîte 1 · 4 bobines", "Boîte 1 · 1 bobine"), ("nl", "Doos 1 · 4 spoelen", "Doos 1 · 1 spoel")):
    got = label(4, lang), label(1, lang)
    ok(f"{lang}: four, one", got == (many, single), got)
done()
