"""A foreign web page open in the same browser changes nothing, also with the kinds of request a browser sends to another
address without asking first: forms, the ping of a link, the report about a page's own rules."""
from helper import Client, begin, done, new_spool, ok, spool
from filament_tool.main import app

begin()
c = Client(app)
i = new_spool()
SAFARI = {"user-agent": "Mozilla/5.0"}      # over plain http no browser says where a request comes from (Sec-Fetch-Site)
for kind in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data; boundary=x", "text/ping", "application/csp-report",
             "Application/CSP-Report; charset=utf-8", "application/reports+json", ""):
    r = c.post(f"/api/spools/{i}/empty", json="PING", headers={**SAFARI, "content-type": kind})
    ok(f"blocked: {kind or 'no type'}", r.status_code == 403 and spool(i)["status"] != "empty", (r.status_code, spool(i)["status"]))
r = c.post("/api/3mf", json="PK", headers={"content-type": "application/csp-report"})
ok("no file either", r.status_code == 415, r.status_code)
r = c.post(f"/api/spools/{i}/empty", headers={**SAFARI, "content-type": "application/json"})
ok("the own page", r.status_code == 200 and spool(i)["status"] == "empty", r.status_code)
i = new_spool()
ok("a script without a browser", c.post(f"/api/spools/{i}/empty").status_code == 200 and spool(i)["status"] == "empty")

done()
