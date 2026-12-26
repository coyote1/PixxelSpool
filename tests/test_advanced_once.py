"""After the update to 1.5 a window tells once what the advanced control is good for: only whoever has a printer and has not
turned it on, after what's new, and never again once it was closed. A new installation reads it in the setup assistant."""
from datetime import date

from helper import Client, begin, done, ok

begin(first_version="1.4.0-beta.1")
from filament_tool import news, settings, updater
from filament_tool.api import system
from filament_tool.main import app

base = {"version": "1.5.0-beta.1", "since": "1.5.0-beta.1", "first_version": "1.4.0-beta.1", "prev_version": "1.4.1-beta.3", "setup_done": True,
        "today": date(2027, 2, 1), "seen": [], "device_seen": [], "host": "docker", "models": [], "facts": {"printer", "counting"}}
due = lambda **k: (news.pick({**base, **k}, updater._ver) or {}).get("id")
ok("told after the update", due() == "advanced-control", due())
ok("what's new comes first", due(since="1.4.1-beta.3") == "1.5.0-beta.1", due(since="1.4.1-beta.3"))
ok("not where it is on already", due(facts={"printer", "counting", "control"}) is None, due(facts={"printer", "counting", "control"}))
ok("not without a printer", due(facts={"counting"}) is None, due(facts={"counting"}))
ok("not on a new installation", due(first_version="1.5.0-beta.1") is None, due(first_version="1.5.0-beta.1"))
ok("the question about counting follows at the next start", due(facts={"printer"}, seen=["advanced-control"]) == "count-installs", due(facts={"printer"}, seen=["advanced-control"]))
c = Client(app)
ok("closed: remembered for the installation", c.request("POST", "/api/news/seen", {"id": "advanced-control"}).status_code == 200 and "advanced-control" in settings.load()["news_seen"], settings.load()["news_seen"])
ok("and it turned nothing on", not settings.load()["lan_control"] and "control" not in system._news_facts()["facts"], settings.load()["lan_control"])
ok("then it is quiet", due(seen=settings.load()["news_seen"]) is None, due(seen=settings.load()["news_seen"]))
shown = c.get("/api/news?show=advanced-control").json()["item"]
ok("the page knows which window", shown["adv"] is True and shown["title"], shown)
done()
