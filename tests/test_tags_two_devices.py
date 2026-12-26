"""Tags of a print chosen on two devices at the same time: each tap changes its own tag only."""
from helper import ROOT, Client, begin, done, ok

begin(update_check=False)
from filament_tool import main

web = Client(main.app)
a, b, c = [web.post("/api/print-tags", json={"name": n}).json()["id"] for n in ("a", "b", "c")]
KEY = "/api/prints/mark/" + "ab" * 32
put = lambda **k: web.put(KEY, json=k).json()
put(star=True, tag=a, on=True)
ok("another device adds one: both are there", put(tag=b, on=True) == {"star": True, "tags": [a, b]})
ok("twice: once", put(tag=b, on=True)["tags"] == [a, b] or put(tag=b, on=True)["tags"] == [b, a])
ok("taken off: the others stay", put(tag=a, on=False) == {"star": True, "tags": [b]})
ok("one deleted meanwhile is not put on", put(tag=999, on=True)["tags"] == [b])
ok("the whole list, as before", put(tags=[c])["tags"] == [c])
js = (ROOT / "filament_tool" / "static" / "js" / "marks.js").read_text()
ok("the window sends the tapped tag, not its list", "setMark(key, { tag, on })" in js and "{ tags: now }" not in js)
done()
