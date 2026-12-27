"""The name a print file gets on the printer: a file from a computer may be called what no memory card takes. Sending it failed without a
word about the reason."""
import ftplib
import re
import types
from helper import DATA, done, ok
from filament_tool import printerfiles

card: dict = {}


class Card:
    """A card as printers have it (FAT), behind ftplib's own check of the command."""

    def nlst(self, d):
        return list(card)

    def size(self, p):
        return card[p]

    def transfercmd(self, cmd):
        if "\r" in cmd or "\n" in cmd:
            raise ValueError("an illegal newline character should not be contained")
        path = cmd.removeprefix("STOR /")
        if re.search(r'[\x00-\x1f\\/:*?"<>|]', path) or len(path.encode()) > 255 or path != path.strip():
            raise ftplib.error_perm("553 Could not create file.")
        return types.SimpleNamespace(sendall=lambda b: card.update({"/" + path: len(b)}), settimeout=lambda s: None, unwrap=lambda: None, close=lambda: None)

    voidcmd = voidresp = quit = lambda self, *a: None


printerfiles._ftp = lambda cfg: Card()
open(DATA + "/a.3mf", "wb").write(b"x" * 100)


def send(name: str, tag: str = "abc123") -> str:
    try:
        return printerfiles.upload_print_file({}, DATA + "/a.3mf", name, tag)
    except Exception as e:
        return repr(e)


for name, want in (("Cube.gcode.3mf", "/Cube.gcode.3mf"), ("Größe „L“ 🐉.gcode.3mf", "/Größe „L“ 🐉.gcode.3mf"), ("Cube.3mf", "/Cube.3mf"),
                   ("v1.2 (final).gcode.3mf", "/v1.2 (final).gcode.3mf"), ("Was?.gcode.3mf", "/Was.gcode.3mf"),
                   ('1:2 Zoll "neu".gcode.3mf', "/12 Zoll neu.gcode.3mf"), ("a\\b\nc.gcode.3mf", "/abc.gcode.3mf"), ("Teil ?.gcode.3mf", "/Teil.gcode.3mf"),
                   ("???.gcode.3mf", "/print.gcode.3mf")):
    card.clear()
    ok(f"{name!r}", send(name) == want, send(name))
card.clear()
for n in ("ü" * 200, "🐉" * 200):
    got = send(n + ".gcode.3mf")
    ok("a long name is cut", got.startswith("/" + n[:50]) and got.endswith(".gcode.3mf"), got)
card["/" + "x" * 220 + ".gcode.3mf"] = 5
got = send("x" * 230 + ".gcode.3mf")
ok("cut to the name of another file: that one stays", got == "/" + "x" * 220 + " (abc123).gcode.3mf" and card["/" + "x" * 220 + ".gcode.3mf"] == 5, got)
done()
