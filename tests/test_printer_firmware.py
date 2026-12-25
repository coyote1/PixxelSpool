"""Newer firmware for a printer: from the printer itself, else from the list in the repository."""
import json, os
from helper import begin, done, ok
from filament_tool import bambu, db, firmware as F, settings, updater
from filament_tool.watcher import Watcher

state = lambda v, u=None: {"info": {"module": [{"name": "mc", "sw_ver": "00.00.01.00"}, {"name": "ota", "sw_ver": v}]},
                           "print": {"upgrade_state": u} if u is not None else {}}
begin()
F._list = F._clean({"asof": "2026-01-01", "versions": {**dict.fromkeys(bambu.MODELS.values(), "01.03.00.00")}})
SHIPPED = F._clean(json.loads(F.FILE.read_text(encoding="utf-8")))
ok("list has every model", set(SHIPPED["versions"]) == set(bambu.MODELS.values()),
   set(bambu.MODELS.values()) ^ set(SHIPPED["versions"]))
ok("unknown before the answer", F.check({}, "H2C") is None and F.check({"info": {"module": []}}, "H2C") is None
   and F.check({"info": {"module": "x"}}, "H2C") is None)
ok("older", F.check(state("01.02.00.00"), "H2C")["new"] == "01.03.00.00")
ok("same", F.check(state("01.03.00.00"), "H2C")["new"] == "")
ok("newer than the list", F.check(state("01.10.00.00"), "H2C")["new"] == "")
ok("list says so itself", F.check(state("01.02.00.00"), "H2C")["asof"] == "2026-01-01")
ok("printer itself", F.check(state("01.03.00.00", {"new_ver_list": [{"name": "ota", "new_ver": "01.04.00.00"}]}),
                             "H2C") == {"now": "01.03.00.00", "new": "01.04.00.00", "asof": ""})
ok("older field", F.check(state("01.03.00.00", {"ota_new_version_number": "01.05.00.00", "new_ver_list": None}),
                          "H2C")["new"] == "01.05.00.00")
ok("nonsense", F.check(state("01.03.00.00", {"new_ver_list": ["x", {"name": "ota", "new_ver": 7}]}), "H2C")["new"] == ""
   and F.check(state("abc"), "H2C") is None)
ok("unknown model", F.check(state("01.00.00.00"), "")["new"] == "")
ok("a bad list", F._clean({"asof": "x", "versions": {}}) == {} and F._clean([]) == {}
   and F._clean({"asof": "2027-01-01", "versions": {"H2C": "<b>", "Foo": "01.01.01.01",
                                                    "A1": "01.10.00.00"}})["versions"] == {"A1": "01.10.00.00"})

# reading the list
os.environ.pop("FILAMENT_MOCK", None)
asked = []


def get(url, limit=0):
    asked.append(url)
    return json.dumps(LIST).encode()


updater._get = get
LIST = {"asof": "2027-01-05", "versions": {"H2C": "01.04.00.00"}}
F.refresh()
ok("list from the repository", F.check(state("01.03.00.00"), "H2C")["new"] == "01.04.00.00"
   and asked[0].endswith("/main/filament_tool/firmware.json"))
F.refresh()
ok("once a day", len(asked) == 1)
F._next = 0
LIST = {"asof": "2026-01-05", "versions": {}}
F.refresh()
ok("an older list does not count", F.newest()["asof"] == "2027-01-05")
F._next = 0
updater._get = lambda *a, **k: (_ for _ in ()).throw(ValueError("no net"))
F.refresh()
ok("no internet", F.newest()["asof"] == "2027-01-05")
settings.save({"update_check": False})
ok("switched off", F.check(state("01.03.00.00"), "H2C")["new"] == "")
settings.save({"update_check": True})


class Printer:
    def __init__(s, v):
        s.v = v
    def snapshot(s):
        return state(s.v)


bambu.get = lambda pid: {"serial": "31B0"}
bambu.name_of = lambda pid: "P-" + pid
w = Watcher.__new__(Watcher)
w.get_printers = lambda: {"a": Printer("01.03.00.00"), "b": Printer("01.02.00.00"), "c": Printer("01.04.00.00")}
ok("one entry for both", w._firmware() is True and w._firmware() is False)
with db.session() as c:
    r = [dict(x) for x in c.execute("SELECT * FROM notices WHERE key LIKE 'fw:%'")]
ok("text", len(r) == 1 and json.loads(r[0]["args"]) == ["P-a, P-b", "01.04.00.00", "01.02.00.00, 01.03.00.00"]
   and r[0]["level"] == "info", r)

done()
