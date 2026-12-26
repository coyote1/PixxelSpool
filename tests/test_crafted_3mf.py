"""A crafted 3MF file of a few hundred bytes: read at once. An endless word without a value in the model, or endless spaces in the
name of a profile, kept the whole app busy for hours: while Python looks for a pattern, nothing else runs."""
import io, json, time, zipfile
from helper import done, ok
from filament_tool import threemf

N = 60_000          # took 3 to 10 s before, ten times as much a hundred times as long


def read(model: str, **settings) -> tuple:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("3D/3dmodel.model", model)
        z.writestr("Metadata/project_settings.config", json.dumps(settings))
    t = time.thread_time()
    return threemf.analyze(b.getvalue()), time.thread_time() - t


for name, model in (("item", f"<build><item {'a' * N}/></build>"), ("point", f'<object id="1"><vertex {"a:" * (N // 2)}/></object>'),
                    ("component", f'<object id="1"><component {"a" * N}/></object>')):
    took = read(f"<model>{model}</model>")[1]
    ok(f"endless word: {name}", took < 1, took)
res, took = read("<model/>", filament_colour=["#112233"], filament_settings_id=["A" + " " * N + "x"])
ok("endless spaces in a profile", took < 1, took)

names = ["Bambu PLA Basic @BBL H2C", "Mine", "@BBL A1", "Two  @ x @ y"]
got = [f["profile"] for f in read("<model/>", filament_colour=["#112233"] * 4, filament_settings_id=names)[0]["filaments"]]
ok("names of the profiles as before", got == ["Bambu PLA Basic", "Mine", "", "Two"], got)
cube = '<vertices><vertex x="0" y="0" z="0"/><vertex z="0"\ty="0" x="10"/><vertex x="0" y="10" z="0"/><vertex x="0" y="0" z="10"/></vertices>'
sides = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in ((0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)))
got = read(f'<model><object id="1"><mesh>{cube}<triangles>{sides}</triangles></mesh></object><object id="2"><components>'
           f'<component p:path="/3D/3dmodel.model" objectid="1"/></components></object><build><item objectid="2" printable="1"/></build></model>')[0]
ok("a real model is read as before", [(o["oid"], o["volume_cm3"]) for o in got["objects"]] == [("2", 0.167)], got["objects"])

done()
