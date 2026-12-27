"""The 3D view of a print file that is too large or broken: it says which, and never an answer no browser can read."""
import json
import struct
from helper import Client, begin, done, ok, print_file
from filament_tool import archive, main, toolpath

begin(archive=True)
c = Client(main.app)
CODE = "M83\n; CHANGE_LAYER\n; Z_HEIGHT: 0.2\n; FEATURE: Outer wall\nG1 X10 Y10\nG1 X50 Y10 E1\nG1 X50 Y50 E1\nG1 X10 Y50 E1\n"


def view(code: str):
    sha = archive.keep(print_file(files={"Metadata/plate_1.gcode": code}).getvalue(), "Box.gcode.3mf")
    r = c.get(f"/api/archive/{sha}/toolpath?plate=1")
    return r.content if r.status_code == 200 else r.json()["error"]


def head(data: bytes) -> dict:
    def no(name):
        raise ValueError(name)
    return json.loads(data[4:4 + struct.unpack("<I", data[:4])[0]], parse_constant=no)


ok("a good one", head(view(CODE))["count"] == 3)
most, toolpath.MAX_SEGMENTS = toolpath.MAX_SEGMENTS, 2
got = view(CODE + ";")
ok("too many paths: too large, not damaged", got == "The file is too large.", got)
toolpath.MAX_SEGMENTS = most
got = view(CODE.replace("X50", "X1e999"))
ok("a number without end: damaged", got == "The print file is damaged", got)
for z in ("nan", "1e999"):
    try:
        got = head(view(CODE.replace("0.2", z)))["z"]
    except ValueError as e:
        got = repr(e)
    ok(f"a layer height of {z}: the browser can read the answer", got == [None] or got == [0.0], got)
done()
