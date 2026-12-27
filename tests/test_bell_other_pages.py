"""The bell on several pages at once: read or deleted on one, the others know. With the old number there, the next notice came
without a word."""
from helper import ROOT, Client, begin, done, ok
from filament_tool import notices
from filament_tool.api import messages
from filament_tool.main import app

begin()
told = []
messages.broadcast = told.append
bell = lambda: [(m["unread"], m["last"]) for m in told if m["type"] == "notices"]
c = Client(app)
for i in range(3):
    notices.add("print", f"finish:{i}", "Print finished: {0}", ["Vase"])
last = notices.unread()["last"]
ok("read here", c.post("/api/notices/read", json={}).json()["unread"] == 0 and bell() == [(0, last)], told)
told.clear()
ok("one deleted here", c.delete(f"/api/notices/{last}").status_code == 200 and bell() == [(0, last - 1)], told)
told.clear()
ok("all deleted here", c.delete("/api/notices").status_code == 200 and bell() == [(0, 0)], told)

js = (ROOT / "filament_tool" / "static" / "js" / "bell.js").read_text(encoding="utf-8")
ok("a new one is told also when it took the place of another (the number is the same)", "n.last > bell.last && n.unread) loadBell(true)" in js)
done()
