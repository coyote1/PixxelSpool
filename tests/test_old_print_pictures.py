"""After a few hundred prints the oldest pictures make room (stats.THUMBS_MAX). A print whose file is in the print archive keeps its
picture in the lists: it comes from there."""
from helper import Client, begin, done, ok, print_file
from filament_tool import archive, db, main, stats

begin(archive=True)
c, PNG = Client(main.app), b"\x89PNG\r\n\x1a\n"


def file(name: str, **more):
    return archive.keep(print_file(minutes=30, files={"Metadata/note.txt": name, **more}).getvalue(), name + ".gcode.3mf")


with_pic, without = file("Vase", **{"Metadata/plate_1.png": PNG}), file("Clip")
stats.THUMBS_MAX = 40
with db.session(write=True) as conn:
    for i, sha in enumerate([with_pic, without, None] + [None] * 20, 1):
        conn.execute("INSERT INTO prints (id, task, name, file, state, grams, archive, plate) VALUES (?, ?, ?, ?, 'finish', 10, ?, 1)",
                     (i, f"{1000 + i}|p", f"Print {i}", f"Print {i}", sha))
        stats.save_thumb(f"{1000 + i}", f"Print {i}", PNG, PNG)


def shown(path: str) -> dict:
    return {p["id"]: p["thumb"] for p in c.get(path).json()["prints"]}


for path in ("/api/prints/list?limit=100", "/api/stats"):
    got = shown(path)
    ok(f"{path}: the newest have theirs", got[23] and got[20], got)
    ok(f"{path}: the oldest has the one from its file", got[1] is True, got)
    ok(f"{path}: none where there is none", got[2] is False and got[3] is False, got)
    wrong = [i for i, t in got.items() if t != (c.get(f"/api/prints/{i}/thumb").status_code == 200)]
    ok(f"{path}: what is promised is there", not wrong, wrong)
part = file("Set", **{"Metadata/plate_1.png": PNG, "Metadata/plate_1.gcode": ";", "Metadata/plate_2.gcode": ";"})
with db.session(write=True) as conn:
    conn.execute("INSERT INTO prints (id, task, name, file, state, grams, archive, plate) VALUES (99, '1099|p', 'Set', 'Set', 'finish', 10, ?, 2)", (part,))
ok("a plate without a picture beside one with: none is promised", shown("/api/prints/list?limit=100")[99] is False
   and c.get("/api/prints/99/thumb").status_code == 404)
archive.remove(with_pic)
ok("its file is gone: no picture any more", shown("/api/prints/list?limit=100")[1] is False)
done()
