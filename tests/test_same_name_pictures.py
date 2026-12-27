"""Prints of the same name from the SD card or the LAN (no job id of their own): another plate, another file. Each keeps its own
picture, also without the print archive or once its file has been removed there ("Your prints and their pictures stay")."""
import io
import time
import zipfile
from helper import Client, begin, done, ok, printer, prints, step, tray, unit, watcher
from filament_tool import archive, bambu, main, printerfiles, stats

begin(archive=True)
c = Client(main.app)


def file(tag: str, *plates) -> bytes:
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("Metadata/slice_info.config", "<config>" + "".join(
            f'<plate><metadata key="index" value="{p}"/><metadata key="prediction" value="1800"/><metadata key="weight" value="10"/>'
            f'<filament id="1" type="PLA" color="#00AE42" used_g="10"/></plate>' for p in plates) + "</config>")
        for p in plates:
            z.writestr(f"Metadata/plate_{p}.gcode", ";" + tag)
            z.writestr(f"Metadata/plate_{p}.png", b"\x89PNG\r\n\x1a\n" + f"{tag}{p}".encode())
    return f.getvalue()


p = printer("p1", {"A1": 10})
w = watcher()
step(p, w, gcode_state="IDLE", ams=unit(tray(0)))


def run(data: bytes, plate: int, **ids) -> None:
    """Prints this plate; what BambuThread._fetch_weights keeps of its file is there meanwhile."""
    step(p, w, gcode_state="PREPARE", subtask_name="Box", mc_percent=0, mc_remaining_time=30, subtask_id="0", task_id="0", **ids)
    jb = bambu.job(p.snapshot())
    stats.save_thumb(jb["task"], jb["name"], *printerfiles.plate_pngs(zipfile.ZipFile(io.BytesIO(data)), plate))
    p.archived = {"task": jb["task"], "name": jb["name"], "sha": archive.keep(data, "Box.gcode.3mf"), "plate": plate}
    step(p, w, gcode_state="RUNNING", mc_percent=1)
    step(p, w, mc_percent=60, mc_remaining_time=10)
    step(p, w, gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
    time.sleep(1.1)         # the start of a print is part of its name


def shown() -> list:
    return [c.get(f"/api/prints/{r['id']}/thumb").content[8:].decode() for r in prints()]


two, other = file("two", 1, 2), file("other", 1)
run(two, 1)
run(two, 2)
run(other, 1)
run(two, 1, job_id="14")
ok("each has its picture", shown() == ["two1", "two2", "other1", "two1"], shown())
# two printers at once, each with a file of this name: the job of both reads the same
q = printer("p2", {"A1": 10}, alone=False)
step(q, w, gcode_state="IDLE", ams=unit(tray(0)))
for t, data in ((p, two), (q, other)):
    step(t, w, gcode_state="PREPARE", subtask_name="Box", mc_percent=0, mc_remaining_time=30, subtask_id="0", task_id="0", job_id="0")
    jb = bambu.job(t.snapshot())
    stats.save_thumb(jb["task"], jb["name"], *printerfiles.plate_pngs(zipfile.ZipFile(io.BytesIO(data)), 1))
    t.archived = {"task": jb["task"], "name": jb["name"], "sha": archive.keep(data, "Box.gcode.3mf"), "plate": 1}
    step(t, w, gcode_state="RUNNING", mc_percent=1)
    step(t, w, mc_percent=60, mc_remaining_time=10)
for t in (p, q):
    step(t, w, gcode_state="FINISH", mc_percent=100, mc_remaining_time=0)
    time.sleep(1.1)
ALL = ["two1", "two2", "other1", "two1", "two1", "other1"]
ok("two printers at once", shown() == ALL, shown())
c.request("DELETE", "/api/archive")
ok("the archive is emptied: still", shown() == ALL, shown())
done()
