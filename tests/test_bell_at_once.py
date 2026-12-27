"""A notice that came with a button at the printer or a file from the slicer is told to the open pages at once, not with the next one."""
import os
import tempfile
from helper import begin, done, ok
from filament_tool.api import hass, queue, virtualprinter

begin()
told = []
for m in (hass, virtualprinter):
    m.broadcast = told.append
bell = lambda: [m["unread"] for m in told if m["type"] == "notices"]
queue.start_next = lambda pid: "Vase"
hass._button_press("p1", {})
ok("started with a button", bell() == [1], told)
told.clear()
f = tempfile.NamedTemporaryFile(suffix=".gcode.3mf", delete=False)
f.write(b"no print file")
f.close()
virtualprinter._vp_file(f.name, "Part.gcode.3mf", 1)
ok("from the slicer", bell() == [2], told)
if os.path.exists(f.name):
    os.unlink(f.name)

done()
