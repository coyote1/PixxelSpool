"""A print file with several plates: every plate gets an entry, from the page as chosen there, from the slicer all of them."""
import os
import tempfile
import zipfile
from helper import Client, begin, done, notes, ok, print_file
from filament_tool import archive, db, printqueue, settings
from filament_tool.api import hass, queue as queue_api, virtualprinter
from filament_tool.main import app

begin(archive=True, update_check=False)


def several(n, code=None) -> bytes:
    """n plates in the slice info, of which only `code` (default: none of them is told apart) have their G-code"""
    f = print_file(plate_extra="", files={f"Metadata/plate_{i}.gcode": "G1" for i in code or []})
    old, new = zipfile.ZipFile(f), tempfile.TemporaryFile()
    with zipfile.ZipFile(new, "w") as z:
        for name in old.namelist():
            text = old.read(name).decode()
            if name.endswith("slice_info.config"):
                one = text[len("<config>"):-len("</config>")]
                text = "<config>" + "".join(one.replace('"index" value="1"', f'"index" value="{i}"').replace('used_g="42"', f'used_g="{40 + i}"') for i in range(1, n + 1)) + "</config>"
            z.writestr(name, text)
    new.seek(0)
    return new.read()


def queue():
    with db.session(write=True) as c:
        printqueue.ensure(c)
        got = [(r["plate"], r["copies"]) for r in c.execute("SELECT plate, copies FROM queue ORDER BY pos")]
        c.execute("DELETE FROM queue")
    return got


web = Client(app)
sha = archive.keep(several(4), "Dragon.gcode.3mf")
add = lambda **k: web.post("/api/queue", json={"sha": sha, **k})
queue()
r = add(plates=[4, 1, 3], copies=2)
ok("three of four plates, in the order of the file", r.status_code == 200 and queue() == [(1, 2), (3, 2), (4, 2)], r.text[:200])
ok("one plate as before", add(plate=2).status_code == 200 and queue() == [(2, 1)])
ok("no plate named: the first one", add().status_code == 200 and queue() == [(1, 1)])
for bad in ([], [9], [1, 9], ["1"], "1", [True], [[1]]):
    r = add(plates=bad)
    ok(f"refused, nothing added: {bad}", r.status_code == 409 and queue() == [], (r.status_code, r.text[:200]))
with db.session(write=True) as c:
    for _ in range(printqueue.MAX_ENTRIES - 2):
        printqueue.add(c, sha, 1, None)
r = add(plates=[1, 2, 3])
ok("no room for all of them: none is added", r.status_code == 409 and len(queue()) == printqueue.MAX_ENTRIES - 2, r.text[:200])

m = archive.meta(archive.keep(several(4, code=[2, 3]), "Half.gcode.3mf"))
ok("only plates with their G-code", [p["plate"] for p in m["plates"]] == [2, 3], m["plates"])

# archived before 1.5: the notes beside the file still name plates without G-code
old = archive.keep(several(4, code=[2, 3]), "Half.gcode.3mf")
f = archive.path(old)
info = archive._read_meta(f)
info["plates"] = [{**info["plates"][0], "plate": n} for n in (1, 2, 3, 4)]
info.pop("gcode_read", None)
archive._write_meta(f, info)
ok("an old entry is read once more: only plates with their G-code", [p["plate"] for p in archive.meta(old)["plates"]] == [2, 3] and archive._read_meta(f).get("gcode_read"))
info["plates"] = [{**info["plates"][0], "plate": n} for n in (1, 2, 3, 4)]
archive._write_meta(f, info)
ok("the list of the archive counts them the same way", [[p["plate"] for p in x["plates"]] for x in archive.listing() if x["sha"] == old] == [[2, 3]])
with db.session(write=True) as c:
    c.execute("INSERT INTO queue (pos, sha, plate, copies) VALUES (0, ?, 1, 1)", (old,))
said = [e for e in web.get("/api/queue").json()["entries"] if e["sha"] == old]
ok("an entry whose plate has no G-code says why it waits", [e["why"] for e in said] == ["This plate is not in the print file"], said)
queue()
r = add(plates=[1, 2], sha="0" * 64)
ok("file gone from the archive: the message says so", r.status_code == 409 and "no longer in the archive" in r.text, (r.status_code, r.text[:200]))


def slicer(raw, plate):
    fd, path = tempfile.mkstemp()
    os.write(fd, raw)
    os.close(fd)
    virtualprinter._vp_file(path, "Dragon.gcode.3mf", plate)
    return queue()


ok("sent without a print command: all plates", slicer(several(4), None) == [(1, 1), (2, 1), (3, 1), (4, 1)])
ok("and the message says so", ("Received from the slicer: {0}. Its {1} plates are in the print queue.", ["Dragon", 4]) in notes(), notes())
ok("print command: its plate", slicer(several(4), 3) == [(3, 1)])
ok("print command with a plate that is not there: the first one", slicer(several(4), 7) == [(1, 1)])
ok("a single plate as before", slicer(print_file().getvalue(), None) == [(1, 1)])
settings.save({"lang": "de"})
ok("name with its plate, in the language of the app", queue_api.plate_of({"plate": 2, "plates": 3}) == " · Platte 2" and queue_api.plate_of({"plate": 1, "plates": 1}) == "")
ha = hass._ha_print({"id": 1, "name": "Dragon.gcode.3mf", "plate": 2, "plates": 3})
ok("Home Assistant: the next print says which plate", ha["name"] == "Dragon · Platte 2" and hass._ha_print({"id": 1, "name": "Dragon.gcode.3mf", "plate": 1, "plates": 1})["name"] == "Dragon.gcode.3mf", ha)
r = web.post("/api/queue/next", json={"printer": "none"})
ok("why it does not start, in the language of the app", r.status_code == 409 and "Drucker" in r.text, (r.status_code, r.text[:200]))
done()
