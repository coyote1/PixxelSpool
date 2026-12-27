"""The file with the password: when it cannot be read any more the app stays closed instead of standing open."""
import json, os
from helper import Client, begin, done, ok
from filament_tool import auth
from filament_tool.api import signin
from filament_tool.main import app

begin(lang="de")
c = Client(app)
status = lambda p="/api/overview": c.get(p).status_code
ROOT_USER = hasattr(os, "geteuid") and os.geteuid() == 0  # may read everything: nothing to test then
ok("no password: open", status() == 200)
code = auth.set_password("secret1")
ok("password: closed", status() == 401)
content = auth.PATH.read_text()
ok("rights", oct(auth.PATH.stat().st_mode)[-3:] == "600" == oct(auth.SPARE.stat().st_mode)[-3:])
session = auth.token()
c.cookies.update({auth.COOKIE: session})
ok("signed in", status() == 200)
for name, do in (("broken", lambda: auth.PATH.write_text(content[:40])), ("empty", lambda: auth.PATH.write_text("")),
                 ("list", lambda: auth.PATH.write_text("[]")), ("no rights", lambda: os.chmod(auth.PATH, 0))):
    if name == "no rights" and ROOT_USER:
        continue
    now = auth.SPARE.read_text()
    do()
    c.cookies.clear()
    ok(f"{name}: spare copy counts, closed", status() == 401, status())
    c.cookies.update({auth.COOKIE: session})
    ok(f"{name}: still signed in", status() == 200, status())
    auth.SPARE.unlink()
    c.cookies.clear()
    ok(f"{name}, no spare: closed", status() == 503 and status("/") == 503 and status("/api/auth") == 503,
       (status(), status("/"), status("/api/auth")))
    try:
        ok(f"{name}: PixxelSpool starts", signin.password_hint() is False)
    except auth.Unreadable:
        ok(f"{name}: PixxelSpool starts", False)
    ok(f"{name}: no new password from outside", c.post("/api/auth/password", json={"password": "hacker1"}).status_code == 503)
    ok(f"{name}: page says why", "Kennwort" in c.get("/").text, c.get("/").text)
    try:
        auth.token()
        ok(f"{name}: nothing overwritten", False)
    except auth.Unreadable:
        ok(f"{name}: nothing overwritten", not auth.SPARE.exists())
    if auth.PATH.exists():
        os.chmod(auth.PATH, 0o600)
    auth.PATH.write_text(now)
    auth._save(json.loads(now))
    ok(f"{name}: readable again", status() == 401)
auth.PATH.write_text("x")
auth.disable()
ok("reset on the device", not auth.PATH.exists() and not auth.SPARE.exists() and status() == 200)

done()
