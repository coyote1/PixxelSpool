"""The number of a printer (p1, p2 …) is never given to another one: Home Assistant knows the printers by it. The same printer
added again gets its old one back. Also after a restart, after the last printer is gone, and after a restored backup."""
import io
import json
import zipfile
from helper import DATA, Client, begin, done, ok
from pathlib import Path

begin()
from filament_tool import bambu, db
from filament_tool.main import app

c = Client(app)
ONE, TWO, THREE, FOUR = "31B000000000001", "039000000000002", "22E000000000003", "20P000000000004"
FILE = Path(DATA) / "printer_ids.json"


def add(serial, pid=None):
    r = c.put("/api/bambu/config", json={"id": pid, "name": serial, "ip": "127.0.0.1", "serial": serial, "code": "12345678"})
    assert r.status_code == 200, r.text
    return r.json()["id"]


def gone(pid):
    assert c.request("DELETE", f"/api/bambu/config?printer={pid}").status_code == 200


def here():
    return {p["id"]: p["serial"] for p in bambu.printers()}


for p in list(here()):
    gone(p)
FILE.unlink(missing_ok=True)

# an installation from before: printers there, one deleted earlier (a gap), no file with the numbers yet
bambu._write([{"id": "p1", "name": "One", "ip": "127.0.0.1", "serial": ONE, "code": "12345678"}, {"id": "p3", "name": "Two", "ip": "127.0.0.1", "serial": TWO, "code": "12345678"}])
before = bambu.CONFIG.read_bytes()
bambu.remember_ids()
ok("the printers stay as they are", bambu.CONFIG.read_bytes() == before)
ok("no serial number in the file", ONE not in FILE.read_text() and TWO not in FILE.read_text(), FILE.read_text())
gone("p3")
ok("another printer gets a new number", add(THREE) == "p4", here())
ok("the same printer gets its own back", add(TWO.lower()) == "p3", here())
ok("nothing else changed", here() == {"p1": ONE, "p4": THREE, "p3": TWO}, here())

# all gone: bambu.json goes with the last one, the numbers do not
for p in list(here()):
    gone(p)
ok("no printer left", not bambu.CONFIG.exists() and not here())
ok("still a new number", add(FOUR) == "p5", here())
ok("and the old one for the old printer", add(ONE) == "p1", here())

# another printer at the same place (changed, not deleted) keeps the place
ok("changed", add(THREE, "p1") == "p1" and here()["p1"] == THREE)
ok("the one before is a printer of its own now", add(ONE) == "p6", here())

# a backup from before the newest printers
from filament_tool.api import backups
path = Path(backups._backup_zip(1))
blob = path.read_bytes()
path.unlink()
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    ok("the backup knows the numbers", set(json.loads(z.read("printer_ids.json"))) == {f"p{n}" for n in (1, 3, 4, 5, 6)}, z.namelist())
ok("one more", add(TWO) == "p3" and add("01P000000000007") == "p7", here())


def restore(content):
    f = Path(DATA) / "up.zip"
    f.write_bytes(content)
    return backups._restore_upload(f, "")


r = restore(blob)
ok("restored", r.get("ok") and set(here()) == {"p1", "p5", "p6"} and "printer_ids.json" not in r["restored"], (r, here()))
ok("the number of a printer the backup does not know stays taken", add("01S000000000008") == "p8", here())

# the same backup on a new device
for p in list(here()):
    gone(p)
FILE.unlink()
restore(blob)
ok("a deleted printer's number stays taken there, too", add("01S000000000009") == "p7" and add(TWO) == "p3", here())

# a backup without the printers (no password): on a new device they are added by hand, in any order, and find their own spools and prints
gone("p1")      # (had two numbers above)
was = here()
path = Path(backups._backup_zip(0))
blob = path.read_bytes()
path.unlink()
with zipfile.ZipFile(io.BytesIO(blob)) as z:
    ok("no serial number and no code in it", not any(x.encode() in z.read(n) for n in z.namelist() for x in (*was.values(), "12345678")) and "bambu.json" not in z.namelist())
for p in list(here()):
    gone(p)
FILE.unlink()
ok("restored without printers", restore(blob).get("ok") and not here(), here())
for pid, serial in reversed(was.items()):
    add(serial)
ok("each has its number again", here() == was, (here(), was))

# damaged or not writable: adding and deleting go on
FILE.write_text("[1")
ok("damaged file", add("01S00000000000A") == "p8", here())
save = bambu.jsonfile.save


def full(path, *a, **k):
    if path == FILE:
        raise OSError(28, "No space left on device")
    return save(path, *a, **k)


bambu.jsonfile.save = full
try:
    ok("disk full", add("01S00000000000B") == "p9" and "p9" in here())
    gone("p9")
    ok("deleted all the same", "p9" not in here())
finally:
    bambu.jsonfile.save = save
ok("goes with a reset", "printer_ids.json" in db.RESET_FILES)
done()
