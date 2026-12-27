"""Print files whose amounts are written with a decimal comma, that name no filament at all, or with a plate without a picture."""
import io
import time
import zipfile
from helper import Client, begin, done, mock_printer, ok, tray
from filament_tool import archive, bambu, printerfiles
from filament_tool.api import queue, signin
from filament_tool.main import app

begin(archive=True, update_check=False)
signin.adv_why = lambda: ""
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "on": True}
web = Client(app)


def file(filaments, plates=(1,), pictures=()):
    """filaments: (id, RRGGBB, grams as they stand in the file); the picture of a plate names it"""
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("Metadata/slice_info.config", "<config>" + "".join(
            f'<plate><metadata key="index" value="{n}"/><metadata key="prediction" value="3600"/>'
            + "".join(f'<filament id="{i}" type="PLA" color="#{c}" used_m="1,5" used_g="{g}"/>' for i, c, g in filaments) + "</plate>" for n in plates) + "</config>")
        z.writestr("Metadata/project_settings.config", '{"filament_colour": ["#FF0000", "#0000FF"], "filament_type": ["PLA", "PLA"]}')
        z.writestr("3D/3dmodel.model", "<model></model>")
        for n in plates:
            z.writestr(f"Metadata/plate_{n}.gcode", "G1 X1")
        for n in pictures:
            z.writestr(f"Metadata/plate_{n}.png", b"\x89PNG%d" % n)
    return f.getvalue()


t = mock_printer("h", {"print": {"gcode_state": "IDLE", "ams": {"ams": [{"id": "0", "tray": [tray(0), tray(1, color="0000FFFF")]}], "tray_exist_bits": "3"}}})
t.state.update(trays=bambu.ha_trays(t.raw), ams_known=True)
start = lambda data: queue.pick_slots({"sha": archive.keep(data, "Cube.gcode.3mf"), "plate": 1}, "h")

comma = file(((1, "FF0000", "12,50"), (2, "0000FF", "3,25")))
p = archive.describe(zipfile.ZipFile(io.BytesIO(comma)))["plates"][0]
ok("comma: the amounts in the archive", (p["grams"], [f["grams"] for f in p["filaments"]]) == (15.8, [12.5, 3.25]), p)


def checked(data):
    job = web.request("POST", "/api/3mf/jobs", data=data).json()["id"]
    while not (j := web.get(f"/api/3mf/jobs/{job}").json())["done"]:
        time.sleep(.02)
    return [(f["exact_g"], f["used"]) for f in j["result"]["filaments"]] if j["result"] else j


ok("comma: the check reads it", checked(comma) == [(12.5, True), (3.25, True)], checked(comma))
# a tiny logo: less than 0.05 g of a color. The print needs it, and a file with several plates adds up
tiny = file(((1, "FF0000", "10.05"), (2, "0000FF", "0.04")), range(1, 8))
ok("the check names a color with 0.04 g on each of seven plates", checked(tiny) == [(70.35, True), (.28, True)], checked(tiny))
ok("comma: every filament gets its slot", start(comma) == ({1: 0, 2: 1}, ""), start(comma))
printerfiles.download_print_file = lambda *a, **k: io.BytesIO(now)
now = comma
ok("comma: booked with the slots the printer says", printerfiles.job_weights({}, "x", 1, [0, 1]) == {"AMS 1 · Slot 1": 12.5, "AMS 1 · Slot 2": 3.25})
ok("... and without them", printerfiles.job_weights({}, "x", 1, [], loaded=bambu.trays(t.raw)) == {"AMS 1 · Slot 1": 12.5, "AMS 1 · Slot 2": 3.25})

# nobody knows what it prints with: it started by itself, no slot named for any filament
got = start(file(()))
ok("no filament in the file: a person decides", got == (None, queue.HOLD[0]), got)

pic = lambda data, n: printerfiles.plate_pngs(zipfile.ZipFile(io.BytesIO(data)), n)[0]
two = file(((1, "FF0000", "5"),), (1, 2, 3), (1, 3))
ok("each plate its own picture, none instead of another one's", [pic(two, n) for n in (1, 2, 3)] == [b"\x89PNG1", None, b"\x89PNG3"], [pic(two, n) for n in (1, 2, 3)])
ok("a plate the file does not have: the first picture, as before", pic(two, 9) == b"\x89PNG1")
done()
