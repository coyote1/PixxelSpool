"""Stars and tags in the print archive, and what a model says about its designer and license."""
import io, types, zipfile
from helper import begin, done, ok, refused
from filament_tool import archive, db, marks, stats
from filament_tool.watcher import Watcher

begin()


def model_file(name, meta="", n=0):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("Metadata/slice_info.config",
                   '<config><plate><metadata key="index" value="1"/><metadata key="weight" value="5"/><filament id="1" type="PLA" color="#0000FF" used_g="5"/></plate></config>')
        z.writestr("3D/3dmodel.model", f'<model>{meta}<resources><object id="{n}"/></resources></model>')
        z.writestr("x", name)
    return b.getvalue()


about = lambda t, d, l: f'<metadata name="Title">{t}</metadata>\n <metadata name="Designer">{d}</metadata><metadata name="License">{l}</metadata>'
a = archive.keep(model_file("a", about("Vase &amp;amp; Co", "&amp;lt;b&amp;gt;Test&amp;lt;/b&amp;gt; Studio", "BY-NC-SA")),
                 "vase.gcode.3mf")
b = archive.keep(model_file("b", about("", "", "")), "box.gcode.3mf")
ok("kept", a and b)
ok("design", archive.meta(a)["design"] == {"title": "Vase & Co", "by": "Test Studio", "license": "BY-NC-SA"},
   archive.meta(a)["design"])
ok("empty", archive.meta(b)["design"] == {})
f = archive.path(a)
m = archive._read_meta(f)
m.pop("design")
archive._write_meta(f, m)
archive.settle()
ok("old file read at the start", archive._read_meta(f).get("design", {}).get("by") == "Test Studio")
m = archive._read_meta(f)
m.pop("design")
archive._write_meta(f, m)
ok("old file read on asking", archive.meta(a)["design"]["license"] == "BY-NC-SA")
with db.session() as c:
    t1 = marks.add(c, "  #Küche ")
    t2 = marks.add(c, "Gift")
    ok("name cleaned", [t["name"] for t in marks.tags(c)] == ["Gift", "Küche"])
    ok("twice", refused(marks.add, c, "KÜCHE"))
    ok("empty name", refused(marks.add, c, " # "))
    ok("rename to other", refused(marks.rename, c, t2, "küche"))
    ok("rename own case", marks.rename(c, t1, "KÜCHE"))
    ok("bad key", refused(marks.put, c, "../x", star=True))
    ok("unknown tags dropped", marks.put(c, a, tags=[t1, 999, "x", t1]) == {"star": False, "tags": [t1]})
    ok("star keeps tags", marks.put(c, a, star=True) == {"star": True, "tags": [t1]})
    for i, (n, s) in enumerate((("vase", a), ("vase", a), ("box", b), ("lose", None))):
        c.execute("INSERT INTO prints (task,name,state,grams,archive,plate) VALUES (?,?,?,?,?,1)",
                  (f"m{i}|", n + " mt", "finish", 5, s))
    pid = c.execute("SELECT id FROM prints WHERE name='lose mt'").fetchone()[0]
    marks.put(c, f"print:{pid}", tags=[t2])
    history = lambda **k: stats.history(c, q=k.pop("q", "mt"), **k)
    ok("star filter", history(star=True)["count"] == 2)
    ok("tag filter", history(tags=[t2])["count"] == 1 and history(tags=[t1, t2])["count"] == 0)
    ok("search by tag", history(q="küche mt")["count"] == 2)
    h = history(sha=a)
    ok("print carries it", h["prints"][0]["star"] and h["prints"][0]["mark"] == a and h["design"]["by"] == "Test Studio"
       and h["stars"])
    ok("used", {t["name"]: t["used"] for t in marks.tags(c)} == {"Gift": 1, "KÜCHE": 1})
L = {x["sha"]: x for x in archive.listing()}
ok("listing", L[a]["star"] and not L[b]["star"])
ok("star goes last", [x[0].stem for x in archive.prune_plan(0)][-1] == a)
with db.session() as c:
    marks.remove(c, t1)
    ok("deleted everywhere", marks.every(c)[a] == {"star": True, "tags": []})
    marks.put(c, a, star=False)
    ok("nothing left", a not in marks.every(c))
    marks.remove(c, t2)

with db.session(write=True) as c:
    t = marks.add(c, "A")
    u = marks.add(c, "B")
    marks.put(c, "print:5", True, [t])
    marks.put(c, "a" * 64, False, [u])
    marks.move(c, 5, "a" * 64)
    e = marks.every(c)
    ok("a print gets its file: both marks together", e["a" * 64] == {"star": True, "tags": [u, t]} and "print:5" not in e, e)
    marks.move(c, 6, "a" * 64)
    ok("a print without marks changes nothing", marks.every(c) == e)
    n = c.execute("INSERT INTO prints (task,name) VALUES ('T1','n')").lastrowid
    marks.put(c, f"print:{n}", star=True)
sha = "ab" * 32
archive.path = lambda s: "/x"
archive.touch = lambda s: None
Watcher._link_archive(types.SimpleNamespace(archived={"sha": sha, "task": "T1", "plate": 1}), "T1", "T1")
with db.session() as c:
    ok("file archived after the print: the star goes to it", c.execute("SELECT archive FROM prints WHERE id=?",
                                                                       (n,)).fetchone()[0] == sha and marks.every(c)[sha]["star"]
       and f"print:{n}" not in marks.every(c), marks.every(c))

done()
