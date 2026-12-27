"""A project file can name the amounts of its last slicing without holding the G-code: "Check 3MF" shows them, but it is no print file. It
went into the queue as ready, and the printer was sent a file it cannot print."""
import io
import time
from types import SimpleNamespace
from helper import Client, begin, done, ok, print_file
from filament_tool import bambu, db, live, printerfiles
from filament_tool.api import prints
from filament_tool.main import app

begin(archive=True, update_check=False)
web = Client(app)
SLICE = "This file is not sliced yet"


def check(data) -> dict:
    job = web.request("POST", "/api/3mf/jobs", data=data).json()["id"]
    for _ in range(200):
        j = web.get(f"/api/3mf/jobs/{job}").json()
        if j["done"]:
            return j["result"]
        time.sleep(.02)


upload = lambda data: web.request("POST", "/api/archive/upload?name=Cube.3mf", data=data)
project, sliced = print_file().getvalue(), print_file(files={"Metadata/plate_1.gcode": "G1 X1"}).getvalue()
p, s = check(project), check(sliced)
ok("the check still shows amount and time", (p["filaments"][0]["exact_g"], p["plates"]) == (42, [{"plate": 1, "grams": 42, "minutes": 60}]), p)
ok("... and says which of them can be printed", (p["printable"], s["printable"]) == (False, True))
r = upload(project)
ok("not taken as a print file, with the reason", r.status_code == 409 and SLICE in r.text, (r.status_code, r.text[:200]))
r = web.post(f"/api/archive/checked/{p['keep']}?name=Cube.3mf")
ok("nor from the check", r.status_code == 409 and SLICE in r.text, (r.status_code, r.text[:200]))
ok("nothing of it stays in the archive", web.get("/api/archive").json()["files"] == [])
ok("the sliced one is taken", upload(sliced).status_code == 200 and web.post(f"/api/archive/checked/{s['keep']}?name=Cube.3mf").status_code == 200)

# read later from the memory card of the printer, for the prints from before the archive
card = {"/Box.3mf": project, "/Vase.gcode.3mf": print_file(files={"Metadata/plate_1.gcode": "G1 X2"}).getvalue()}
bambu.get = lambda pid: {"serial": ""}
bambu.name_of = lambda pid: "P1"
live.printers["p1"] = SimpleNamespace(snapshot=lambda: {"print": {"gcode_state": "IDLE"}})
printerfiles.list_print_files = lambda cfg: list(card)
printerfiles.download_print_file = lambda cfg, path="", **k: io.BytesIO(card[path])
with db.session() as conn:
    conn.executemany("INSERT INTO prints (task, name, state, grams, printer) VALUES (?, ?, 'finish', 42, 'P1')", [("b", "Box"), ("v", "Vase")])
prints.time = SimpleNamespace(sleep=lambda s: None)
prints.thumbs_backfill()
with db.session() as conn:
    got = {r["name"]: bool(r["archive"]) for r in conn.execute("SELECT name, archive FROM prints")}
ok("read from the printer: the sliced file goes into the archive, the project does not", got == {"Box": False, "Vase": True}, got)
done()
