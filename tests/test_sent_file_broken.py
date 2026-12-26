"""A file sent to the virtual printer with a damaged part inside: not into the print queue."""
import io, zipfile
from helper import begin, done, notes, ok, print_file
from filament_tool import db, vprinter
from filament_tool.api import virtualprinter

begin(archive=True)
said = []
vprinter._event = said.append


def queued() -> int:
    with db.session() as conn:
        return conn.execute("SELECT COUNT(*) FROM queue").fetchone()[0]


def send(raw: bytes) -> None:
    f = db.DATA_DIR / "sent.3mf"
    f.write_bytes(raw)
    virtualprinter._vp_file(str(f), "Part.gcode.3mf", 1)


b = io.BytesIO(print_file().getvalue())
with zipfile.ZipFile(b, "a") as z:
    z.writestr("Metadata/model.bin", "G1 X10 Y10\n" * 100)
good = b.getvalue()
bad = good.replace(b"G1 X10 Y10\n", b"G1 X90 Y10\n", 1)
ok("damaged for real", bad != good and zipfile.ZipFile(io.BytesIO(bad)).testzip() == "Metadata/model.bin")
send(bad)
ok("not queued", queued() == 0, said)
ok("said", len(notes()) == 1 and "incomplete" in said[-1], (said, notes()))
send(good)
ok("the whole one is", queued() == 1, said)
done()
