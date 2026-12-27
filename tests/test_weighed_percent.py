"""Weighed: the message names the same percent as the card of the spool (shownPct in static/js/list.js). 865 of 1000 g were 86 % in
the message and 87 % on the card, a full spool 100 % and 99 %."""
import re
from helper import ROOT, begin, done, new_spool, ok

begin()
from filament_tool import brands, db

card = lambda sp: 99 if int(sp["remain_pct"] + 0.5) >= 100 else int(sp["remain_pct"] + 0.5)      # Math.round, and measured_at is set
for net in (1000, 865, 745, 5, 4, 0, 1012):
    i = new_spool(remain_pct=100, opened_at="2026-01-02")
    with db.session(write=True) as c:
        r = brands.weigh(c, i, None, net)
    ok(f"{net} g", r["pct"] == card(r["spool"]) and r["spool"]["measured_at"], (r["pct"], r["spool"]["remain_pct"]))
ok("the rule of the pages is still this one", re.search(r"Math\.round\(sp\.remain_pct\) >= 100 && \([^)]*sp\.measured_at\) \? 99",
   (ROOT / "filament_tool" / "static" / "js" / "list.js").read_text(encoding="utf-8")) is not None)
done()
