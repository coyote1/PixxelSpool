"""The small files in the data folder: written whole or not at all, private from the first byte on; a damaged one stops nothing,
and the factory reset takes the leftovers along."""
import os
import stat
import threading
from pathlib import Path
from helper import DATA, done, ok
from filament_tool import bambu, db, habuttons, halink, homeassistant, jobnames, jsonfile, offsite, push

folder = Path(DATA)
file = folder / "sub" / "a.json"
real, seen, tries = os.replace, [], []
os.umask(0)


def mode(p) -> int:
    return stat.S_IMODE(os.stat(p).st_mode)


def watch(a, b):
    seen.append(mode(a))
    real(a, b)


os.replace = watch
jsonfile.save(file, {"ä": 1}, indent=1, sync=True)
ok("written and read", jsonfile.load(file) == {"ä": 1} and "ä" in file.read_text(encoding="utf-8"))
ok("private, already before it is in its place", seen == [0o600] and mode(file) == 0o600, seen)
ok("nothing left beside it", not list(file.parent.glob("*.tmp")))
left = file.with_name("a.json.tmp")
left.write_text("x")
left.chmod(0o666)
jsonfile.save(file, [1])
ok("a leftover does not pass on its rights", seen[-1] == 0o600, seen)
ok("a list", jsonfile.load(file, list) == [1] and jsonfile.load(file) == {})

for bad in (b"", b"{", b"[]", b"null", "\ud800".encode("utf-8", "surrogatepass")):
    file.write_bytes(bad)
    ok(f"damaged: {bad!r}", jsonfile.load(file) == {})
ok("not there", jsonfile.load(folder / "none.json", list) == [])
jsonfile.save(file, {"old": 1})
try:
    jsonfile.save(file, {(1, 2): 3})
    ok("cannot be written: says so", False)
except TypeError:
    ok("cannot be written: the old file stays", jsonfile.load(file) == {"old": 1})


def busy(a, b):        # Windows, while another thread reads the file
    tries.append(1)
    if len(tries) < 4:
        raise PermissionError()
    real(a, b)


os.replace = busy
jsonfile.save(file, {"w": 1})
ok("file in use: tried again", len(tries) == 4 and jsonfile.load(file) == {"w": 1}, tries)
os.replace = real

inside, other, failed = threading.Event(), threading.Event(), []


def slow(a, b):         # the second one comes while the first is about to finish
    if not inside.is_set():
        inside.set()
        other.wait(0.5)
    real(a, b)


def writer(n):
    try:
        jsonfile.save(file, {"n": n})
    except OSError as e:
        failed.append(repr(e))
    if n == 2:
        other.set()


os.replace = slow
two = [threading.Thread(target=writer, args=(n,)) for n in (1, 2)]
two[0].start()
inside.wait(5)
two[1].start()
for t in two:
    t.join(10)
os.replace = real
ok("two write the same file at once: both do, the later one stays", not failed and jsonfile.load(file) == {"n": 2}, (failed, jsonfile.load(file)))

read, held = Path.read_text, []


def held_for_a_moment(self, *a, **k):       # Windows: a virus scanner, or another thread writes it
    held.append(1)
    if len(held) < 4:
        raise PermissionError()
    return read(self, *a, **k)


halink._save({"links": [{"id": "a", "name": "A", "key": "x"}, {"id": "b", "name": "B", "key": "y"}]})
Path.read_text = held_for_a_moment
halink.remove("a")
Path.read_text = read
ok("file held while reading: tried again, the other device stays", [x["id"] for x in halink._load()["links"]] == ["b"], halink._load())

for f in (bambu.CONFIG, homeassistant.CONFIG, offsite.CONFIG, push.PATH, habuttons.CONF, jobnames.PATH):
    f.write_text("[1")
got = (bambu._read(), homeassistant.load_config(), offsite.load(), push._load(), habuttons.load(), jobnames._load())
ok("all of them damaged: like none", got == ([], None, {}, {}, [], {}), got)

for name in ("auth.tmp", "auth.json.tmp", "settings.json.tmp", "ha_links.tmp", "batch.tmp", "push.json", "options.json"):
    (folder / name).write_text("{}")
db.RESET_MARKER.write_text("")
db._factory_reset()
rest = {x.name for x in folder.iterdir() if x.is_file()}
ok("factory reset: nothing stays but the options of the app package", rest <= {"options.json"}, rest)

done()
