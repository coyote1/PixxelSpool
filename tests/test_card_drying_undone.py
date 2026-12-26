"""An open spool card takes over what the server says about the spool, and keeps what is left out. A new spool put into an AMS slot
and taken back is unopened again: the server has to say that its drying clock is gone, or the card goes on with "Dry the filament"."""
from helper import Client, begin, done, new_spool, ok

begin()
from filament_tool.main import app

c, i = Client(app), new_spool()
card = c.get(f"/api/spools/{i}").json()
ok("unopened: no clock, and said so", "dry_clock" in card and card["dry_clock"] is None, card.get("dry_clock", "left out"))
c.request("PATCH", f"/api/spools/{i}", {"opened_at": "2026-01-02"})
card.update(c.get(f"/api/spools/{i}").json())
ok("opened: the clock runs", bool(card["dry_clock"] and card["dry_clock"]["limit"]), card["dry_clock"])
c.request("PATCH", f"/api/spools/{i}", {"opened_at": None})
card.update(c.get(f"/api/spools/{i}").json())
ok("unopened again: the card has no clock any more", card["opened_at"] is None and card["dry_clock"] is None, card["dry_clock"])
done()
