"""Title, designer and license from a model: what is written into them on purpose cannot keep the app busy."""
import io, time, zipfile
from helper import done
from filament_tool import archive


def model(body, m=zipfile.ZIP_DEFLATED):
    b = io.BytesIO()
    w = zipfile.ZipFile(b, "w", m)
    w.writestr("3D/3dmodel.model", body)
    w.close()
    return zipfile.ZipFile(b)


GOOD = '<model><metadata name="Title" preserve="1">Vase</metadata><metadata name="Designer">Ann &amp;amp; Bo</metadata>\n<metadata name="License">BY-NC</metadata><resources>'
assert archive.design(model(GOOD)) == {"title": "Vase", "by": "Ann & Bo", "license": "BY-NC"}, archive.design(model(GOOD))
assert archive.design(model(GOOD, zipfile.ZIP_BZIP2)) == {}
for evil in ('<metadata name="Title" ' * 20000, '<metadata name="Title">' * 20000,
             '<metadata name="Title">' + "&lt;" * 400 + "</metadata>"):
    t = time.time()
    archive.design(model(evil))
    d = time.time() - t
    assert d < .5, d

done()
