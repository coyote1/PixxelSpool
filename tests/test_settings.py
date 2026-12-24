"""The settings: only known values are stored, whatever is sent, and a restored backup is held to the same rules."""
import json
from helper import done, ok
from filament_tool import db, settings

db.init()
settings.save({"theme": "dark", "currency": "kr", "accent": "#112233"})
before = settings.load()
ok("stored", (before["theme"], before["currency"], before["accent"]) == ("dark", "kr", "#112233"), before)
for name, sent in (("theme", "x"), ("theme", 7), ("accent", "red;}"), ("time_fmt", "25"), ("log_rows", "many"), ("currency", [])):
    try:
        settings.save({name: sent})
    except ValueError:
        pass
    ok(f"{name}: {sent!r} is not taken", settings.load()[name] == before[name], settings.load()[name])
settings.save({"log_rows": 10 ** 9})
ok("a number that is too large: the largest", 1 < settings.load()["log_rows"] < 10 ** 9, settings.load()["log_rows"])
settings.save({"no_such_setting": 1})
ok("unknown ones are left out", "no_such_setting" not in settings.load())
settings.save({"log_rows": before["log_rows"]})

# a backup
base = settings.load()
good = settings.check(json.dumps(base).encode())
ok("a good backup: as it was", {k: good.get(k) for k in base} == base, [k for k in base if good.get(k) != base[k]])
bad = {**base, "currency": "<img src=x>", "accent": "red;}", "theme": "x" * 9000, "store": "<b>", "time_fmt": "25",
       "log_rows": 10 ** 9, "country": "<b>", "date_fmt": "zz"}
r = settings.check(json.dumps(bad).encode())
ok("a damaged one: no markup in the currency", r["currency"] == "img", r["currency"])
ok("and wrong values are left out", not {"accent", "theme", "store", "time_fmt", "date_fmt"} & set(r) and r["log_rows"] < 10 ** 9, r)
empty = settings.check(json.dumps({**base, "theme": "", "accent": "", "country": ""}).encode())
ok("no country is allowed", empty["country"] == "", empty)
settings.restore(json.dumps(bad).encode())
ok("restored: the default instead of nonsense", settings.load()["theme"] == settings.DEFAULTS["theme"], settings.load()["theme"])

done()
