"""A backup from somebody else whose printers have a path for a number: their files stay in their folder. The list of the timelapses of
"../auth" was written over the file with the password: anyone in the network got in."""
import io, json, zipfile
from helper import Client, begin, done, ok
from filament_tool import auth, bambu, db, jsonfile, main, timelapse

begin()
c = Client(main.app)
raw = zipfile.ZipFile(io.BytesIO(c.get("/api/backup/download").content))
files = {n: raw.read(n) for n in raw.namelist()}
ids = ["../auth", "../settings", 'p"><img src=x>', "p7"]
files["bambu.json"] = json.dumps({"printers": [{"id": i, "name": "Printer", "ip": "127.0.0.1", "serial": f"0000000000000{n}", "code": "12345678"} for n, i in enumerate(ids)]})
files["printer_ids.json"] = json.dumps({"../auth": "0" * 16, "p8": "1" * 16})
z = io.BytesIO()
with zipfile.ZipFile(z, "w") as f:
    for n, d in files.items():
        f.writestr(n, d)
r = c.post("/api/backup/restore", data=z.getvalue(), headers={"Content-Type": "application/zip"})
ok("restored", r.status_code == 200, r.text)
auth.set_password("test-password-1")
before = {n: (db.DATA_DIR / n).read_bytes() for n in ("auth.json", "settings.json")}
timelapse._read = lambda cfg, was: []          # the printers answer: no video on them
timelapse.listing({p["id"]: p for p in bambu.printers()})
ok("the password file is as before", (db.DATA_DIR / "auth.json").read_bytes() == before["auth.json"], (db.DATA_DIR / "auth.json").read_text()[:60])
ok("the settings are as before", (db.DATA_DIR / "settings.json").read_bytes() == before["settings.json"])
ok("nobody gets in without the password", Client(main.app).get("/api/overview").status_code == 401)
ok("the printer with a real number is there", [p["id"] for p in bambu.printers()] == ["p7"], [p["id"] for p in bambu.printers()])
ok("nor is such a number kept for later", "../auth" not in jsonfile.load(bambu.IDS) and "p8" in jsonfile.load(bambu.IDS), jsonfile.load(bambu.IDS))

done()
