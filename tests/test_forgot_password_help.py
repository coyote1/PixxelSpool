"""Forgotten password without the recovery code: the sign-in page names the way for every place PixxelSpool runs in. With Docker it
showed those of the Pi, Windows and the Mac, and none of them works there."""
import os
import re
import subprocess
import sys

from helper import DATA, ROOT, Client, begin, done, ok
from filament_tool import auth, main

begin()
js = (ROOT / "filament_tool/static/js/signin.js").read_text(encoding="utf-8")
body = re.search(r"function resetHelp\(\) \{(.*?)\n\}", js, re.S).group(1)
kinds = re.findall(r'k === "(\w+)" \?', body)
ok("every place has its own way", {"pi", "docker", "windows", "mac", "haapp"} <= set(kinds), kinds)
cmd = re.search(r'const DOCKER_RESET = "([^"]+)"', js)
name = re.search(r"container_name: (\S+)", (ROOT / "docker-compose.yml").read_text())[1]
ok("the Docker command names the container of docker-compose.yml", cmd and f"docker exec {name} python -m " in cmd[1], cmd)
ok("the READMEs name the same one", all(cmd and cmd[1] in (ROOT / f).read_text(encoding="utf-8") for f in ("README.md", "README.de.md")))

auth.set_password("only-for-this-test")
ok("closed before", Client(main.app).request("GET", "/api/update").status_code == 401)
module = cmd[1].split(" python ", 1)[1].split() if cmd else ["-c", "pass"]
subprocess.run([sys.executable, *module], cwd=ROOT, env={**os.environ, "PIXXELSPOOL_DOCKER": "1", "PIXXELSPOOL_DATA": DATA}, capture_output=True)
ok("the command opens the running PixxelSpool again", Client(main.app).request("GET", "/api/update").status_code == 200)
done()
