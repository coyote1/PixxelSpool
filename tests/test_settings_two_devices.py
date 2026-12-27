"""Two devices choose something in the same group of settings at the same moment: only the entry chosen is sent, the other one stays."""
from helper import ROOT, Client, begin, done, ok

begin(update_check=False)
from filament_tool import main, settings

web = Client(main.app)
put = lambda **k: web.put("/api/settings", json=k)
r = [put(into={"plugs": {"p1": "switch.a"}}), put(into={"plugs": {"p2": "switch.b"}})]      # neither page knows of the other
ok("two plugs chosen on two devices: both are stored", settings.load()["plugs"] == {"p1": "switch.a", "p2": "switch.b"}, settings.load()["plugs"])
ok("and the answer shows both", r[1].json()["plugs"] == {"p1": "switch.a", "p2": "switch.b"}, r[1].json())
put(into={"plugs": {"p1": None}})
ok("none: only this one goes", settings.load()["plugs"] == {"p2": "switch.b"}, settings.load()["plugs"])
put(into={"today": {"low": False}}), put(into={"today": {"air": False}})
ok("two hints of Today switched off", settings.load()["today"] == {"low": False, "air": False}, settings.load()["today"])
put(into={"room": {"temp": "sensor.t"}}), put(into={"room": {"co2_max": 1500}}), put(into={"room": {"temp": "<b>", "hum": "sensor.h"}})
got = settings.load()["room"]
ok("the room: checked as before", (got["temp"], got["hum"], got["co2_max"]) == ("", "sensor.h", 1500), got)
key = settings.load()["cabinets"][0]["key"]
put(into={"climate": {key: {"temp": "sensor.a", "hum": "sensor.b", "max_hum": 40, "ok_hum": 30}, "??": {"temp": "sensor.c"}}})
ok("a storage", settings.load()["climate"] == {key: {"temp": "sensor.a", "hum": "sensor.b", "max_hum": 40, "ok_hum": 30}}, settings.load()["climate"])
before = settings.load()
put(into={"orders": {"x": 1}, "suppliers": {}, "plugs": "x"}), put(into="x")
ok("nothing else can be changed that way", settings.load() == before)
put(plugs={"p1": "switch.c"})
ok("the whole group, as pages from before send it", settings.load()["plugs"] == {"p1": "switch.c"}, settings.load()["plugs"])

js = (ROOT / "filament_tool" / "static" / "js" / "looks.js").read_text(encoding="utf-8")
ok("the page sends only the entry chosen", "saveSettings({ into: {" in js[js.index("const saveInto"):].split("\n")[0])
done()
