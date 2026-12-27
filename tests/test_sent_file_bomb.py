"""A file sent to the virtual printer that unpacks to far more than any print file: refused without unpacking it (it kept
the queue for received files busy for hours)."""
import io, zipfile
from helper import begin, done, notes, ok, print_file
from filament_tool import archive, db, vprinter
from filament_tool.api import virtualprinter

begin()
unpacked, said = [], []
real = zipfile.ZipFile.testzip
zipfile.ZipFile.testzip = lambda z: (unpacked.append(1), real(z))[1]
vprinter._event = said.append


def send(raw: bytes) -> None:
    f = db.DATA_DIR / "sent.3mf"
    f.write_bytes(raw)
    virtualprinter._vp_file(str(f), "Bomb.gcode.3mf", 1)
    ok("nothing left behind", not f.exists())


limit, archive.MAX_UNZIPPED = archive.MAX_UNZIPPED, 5_000_000
b = io.BytesIO()
with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("Metadata/plate_1.gcode", b"\0" * 6_000_000)
send(b.getvalue())
ok("not unpacked", not unpacked)
ok("said", len(said) == 1 and len(notes()) == 1, (said, notes()))
archive.MAX_UNZIPPED = limit
send(print_file().getvalue())
ok("a real file is still tested and taken", len(unpacked) == 1 and said[-1].endswith("is in the print queue"), (unpacked, said))

done()
