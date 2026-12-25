"""The 3D preview of a print file: a prepared one with nothing but layers is refused before it fills the memory."""
from helper import done, ok, print_file
from filament_tool import archive, toolpath

HEAD = "M83\n;LAYER_CHANGE\n;TYPE:Outer wall\nG1 X10 Y10\nG1 X20 Y10 E1\n"


def preview(gcode: str):
    try:
        return toolpath.build(archive.path(archive.keep(print_file(files={"Metadata/plate_1.gcode": gcode}).getvalue(), "x.gcode.3mf")), 1)
    except ValueError as e:         # what the page answers with "The print file is damaged"
        return type(e).__name__


head, data = preview(HEAD + ";LAYER_CHANGE\nG1 X20 Y10\nG1 X11 Y10 E1\n" * 3)
ok("a small one", len(data) == 4 * 16 and b'"layers":[1,2,3,4]' in head, head)
ok("as many layers as a segment can name", len(preview(HEAD + ";LAYER_CHANGE\nG1 X20 Y10\nG1 X11 Y10 E1\n" * (toolpath.MAX_LAYERS - 1))[1]) == toolpath.MAX_LAYERS * 16)
ok("one more: refused, no error", preview(HEAD + ";LAYER_CHANGE\nG1 X20 Y10\nG1 X11 Y10 E1\n" * toolpath.MAX_LAYERS) == "TooLarge")
ok("nothing but layers", preview(";LAYER:\n" * 200_000) == "TooLarge")
done()
