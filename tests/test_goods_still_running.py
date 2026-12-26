"""An order without filament read from its invoice is on its way until somebody says that it arrived: correcting its credits does not
end that, and its window does not name a day nobody entered."""
import json
import re
import shutil
import subprocess
import sys
from datetime import date, timedelta
from helper import ROOT, Client, begin, done, ok
from filament_tool import creditbook, main, orderbook, settings

begin(update_check=False)
web = Client(main.app)
NO = "DE123456789012345"
day = lambda n: (date.today() - timedelta(days=n)).isoformat()


def order(n: int, **k) -> dict:
    return {"id": "i1", "kind": "other", "name": "Nozzle", "date": day(n), "imported": True, "invoice": {"no": "1"}, "shop_no": NO, "items": [],
            "subtotal": 30, "shipping": 5, "total": 35, "credits_used": 0, "credits_taken": 0, **creditbook.earn_guess(35, 5, day(n)), **k}


running = lambda: [o["id"] for o in orderbook.running_goods(settings.load())]
now = lambda: settings.load()["orders"][0]
settings.save({"orders": [order(3)]})
ok("read from the invoice: on its way", running() == ["i1"])
r = web.patch("/api/orders/i1", json={"credits_earned": 60})
ok("credits corrected: still", r.status_code == 200 and now()["credits_earned"] == 60 and running() == ["i1"], r.text)
settings.save({"orders": [order(3)]})
d = date.fromisoformat(day(3))
r = creditbook.apply_credit_history(f"Order #{NO}\nPending\n{d.day} {d:%b %Y}\n+60")
ok("the credit history names it as pending: still", r["orders"] == 1 and now()["credits_earned"] == 60 and running() == ["i1"], (r, now()))
corrected = now()
web.post("/api/orders/i1/arrived", json={"day": day(1)})
ok("arrived: no more", now()["arrived"] == day(1) and running() == [], now())
arrived = now()
settings.save({"orders": [order(40)]})
ok("an old invoice: arrived long ago", running() == [])

# the day in the window of the order
line = lambda f, name: re.search(rf"^const {name} = .*$", (ROOT / "filament_tool/static/js" / f).read_text(), re.M).group(0)
spools = {"date": day(20), "credits_due": day(-4), "items": [{"id": 1}]}
cases = [order(3), corrected, arrived, spools, {**spools, "credits_due": day(-20)}, {}]
code = "\n".join([line("units.js", "isoDay"), line("prices.js", "todayIso"), line("suppliers.js", "ordArrivedDay")]) + f"\nJSON.stringify({json.dumps(cases)}.map(ordArrivedDay))"
run = [shutil.which("node"), "-p"] if shutil.which("node") else ["/usr/bin/osascript", "-l", "JavaScript", "-e"] if sys.platform == "darwin" else None
if run:
    p = subprocess.run([*run, code], capture_output=True, text=True, timeout=60)
    got = json.loads(p.stdout or "[]")
    ok("window: no day while it is only a guess, the day entered, or 14 days before the credits", got == ["", "", day(1), day(10), "", ""], (got, p.stderr))
done()
