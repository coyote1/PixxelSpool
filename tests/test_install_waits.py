"""install.sh, run again to refresh the setup, waits until PixxelSpool answers: also with an app password (it said "does not start")."""
import re

from helper import ROOT, Client, begin, done, ok
from filament_tool import auth, main

begin()
script = (ROOT / "install.sh").read_text(encoding="utf-8")
paths = re.findall(r"http://127\.0\.0\.1:\$PORT(/[\w/]*)", script)
c = Client(main.app)
ok("the address install.sh waits for is found", len(paths) == 1, paths)
ok("answers without a password", c.request("GET", paths[0]).status_code == 200)
auth.set_password("only-for-this-test")
ok("everything else is closed with one", Client(main.app).request("GET", "/api/update").status_code == 401)
ok("answers with one", Client(main.app).request("GET", paths[0]).status_code == 200, paths)
done()
