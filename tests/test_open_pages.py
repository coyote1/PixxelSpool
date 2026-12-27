"""The language applies to all devices: a page open on another one follows (once, not in a loop), and stays on its view.
Without the
server the status says so. In ounces the phone's keyboard has a decimal key."""
from pathlib import Path

from helper import ROOT, begin, done, ok

begin()
js = Path(ROOT) / "filament_tool" / "static" / "js"
nav, news, spool = ((js / f).read_text(encoding="utf-8") for f in ("nav.js", "news.js", "spool.js"))
box = nav[nav.index("function followLang"):nav.index("async function keepLang")]
ok("every refresh looks whether the language changed", "followLang();" in news[news.index("async function refresh"):news.index("async function startNews")])
ok("not in the middle of something", all(x in box for x in ("panel", "wiz.open", "busyForAsk()", "SORT.on", "typing")))
ok("not again and again when the texts cannot be read", box.index('sessionStorage.getItem("langTried")') < box.index("langReload()"))
ok("back on the view that was open", 'sessionStorage.setItem("langView"' in nav and "langBack();" in news)
ok("ounces have decimals", 'inputmode: WUNIT() === "oz" ? "decimal" : "numeric"' in spool)
live, status = ((js / f).read_text(encoding="utf-8") for f in ("live.js", "status.js"))
ok("the server is gone: the status says that, not that the printer is connected",
   "connectLive.lost ||= new Date()" in live and "connectLive.lost = null" in live and 'connectLive.lost ? conn(T("offline")' in status)
ok("a new day is asked for, a hidden page asks when it is looked at", "d === dayShown || document.hidden" in live and "dayShown = d" in live)
shop = (js / "shopping.js").read_text(encoding="utf-8")
box = next(x for x in news.splitlines() if "loadInsights().then(" in x)
ok("the shop page open here shows an order recorded on another device, once: on its way or below", 'if (view === "shop") loadOrders();' in box, box)
box = shop[shop.index("async function loadOrders"):]
ok("an older answer does not replace a newer one", box.index("inTurn(loadOrders)") < box.index('api("api/orders")') < box.index("if (!mine()) return;"))
done()
