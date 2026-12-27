"""When PixxelSpool can't start, the console says why (docker logs, the journal on the Pi), once and without secrets."""
import logging
import os
import subprocess
import sys
import tempfile

from helper import ROOT, done, ok

data = tempfile.mkdtemp()
code = """
import uvicorn
from contextlib import asynccontextmanager

@asynccontextmanager
async def broken(app):
    raise OSError("no room on the shelf, token=abcdefghijkl")
    yield

def app():      # loaded by uvicorn, as run.py does: it has set up its own logging by then
    from filament_tool import main
    main.app.router.lifespan_context = broken
    return main.app

uvicorn.run(app, factory=True, host="127.0.0.1", port=0)
"""
r = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, timeout=60,
                   env={**os.environ, "PIXXELSPOOL_DATA": data, "FILAMENT_MOCK": "1"})
out = r.stdout + r.stderr
ok("it ends", r.returncode != 0, r.returncode)
ok("the console says why, once", out.count("OSError: no room on the shelf") == 1, out[-1500:])
ok("without the secret", "abcdefghijkl" not in out, out[-600:])
log = open(os.path.join(data, "logs", "pixxelspool.log"), encoding="utf-8").read()
ok("and the log file, once", log.count("OSError: no room on the shelf") == 1, log[-1500:])

from filament_tool import logs      # noqa: E402

logs.setup()
logging.getLogger("uvicorn.error").error("Cancel %s running task(s), timeout graceful shutdown exceeded", 2)
logging.getLogger("uvicorn.error").error("something else")
ok("a page still open at the end is no error, others stay one", [(x["level"], x["msg"][:9]) for x in logs.lines()[:2]] == [("ERROR", "something"), ("INFO", "Cancel 2 ")], logs.lines()[:2])
done()
