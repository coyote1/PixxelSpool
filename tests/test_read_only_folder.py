"""The data folder can only be read (a worn SD card, wrong rights): what makes a backup first says so too."""
import os
from helper import Client, begin, done, new_spool, ok

begin()
from filament_tool import db
from filament_tool.main import app

c, i = Client(app), new_spool()
(db.DATA_DIR / "backups").mkdir(exist_ok=True)
folders = (db.DATA_DIR / "backups", db.DATA_DIR)
if os.geteuid():        # root may write everywhere
    for f in folders:
        os.chmod(f, 0o555)
    try:
        for name, r in (("delete a spool", c.delete(f"/api/spools/{i}")), ("delete several", c.post("/api/spools/bulk", json={"ids": [i], "action": "delete"}))):
            ok(name, (r.status_code, r.json()["error"]) == (507, db.LOCKED), (r.status_code, r.text[:200]))
    finally:
        for f in folders:
            os.chmod(f, 0o755)
r = c.delete(f"/api/spools/{i}")
ok("with the rights back it works", r.status_code == 200, r.text[:200])
done()
