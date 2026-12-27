"""The power goes while an update (or the way back of the update guard) changes the program files, at every single step: the next
start has the whole old or the whole new version, never a mix or nothing at all, and data/ is untouched. With and without git.
In throw-away folders, with the real run.py and guard.py."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from helper import ROOT, done, ok

top = Path(tempfile.mkdtemp())
stubs = top / "stubs"
stubs.mkdir()
(stubs / "uvicorn.py").write_text("import filament_tool.version_a as a, filament_tool.version_b as b\nrun = lambda *x, **k: print('runs', a.v, b.v)\n")
(stubs / "sitecustomize.py").write_text("import os\nos.sync = lambda: None\n")      # it waits for everything else the computer writes
CUT = """import os, sys
from pathlib import Path
sys.path.insert(0, os.getcwd())
from filament_tool import guard
left = [int(sys.argv[1])]
def hook(ev, a):
    if ev in ("os.rename", "os.mkdir", "os.remove", "os.rmdir") or ev == "open" and a[2] & (os.O_WRONLY | os.O_RDWR):
        left[0] -= 1
        if not left[0]:
            os._exit(9)
"""
ENV = {**os.environ, "PYTHONPATH": str(stubs), "PYTHONDONTWRITEBYTECODE": "1"}
ENV.pop("PIXXELSPOOL_DATA")


def tree(d: Path, v: str) -> Path:
    f = d / "filament_tool"
    f.mkdir(parents=True)
    for n in ("__init__.py", "guard.py", "host.py"):
        shutil.copy2(ROOT / "filament_tool" / n, f / n)
    shutil.copy2(ROOT / "run.py", d / "run.py")
    (f / "portcheck.py").write_text("check = lambda *a: None\n")
    for n in ("version_a.py", "version_b.py"):
        (f / n).write_text(f"v = '{v}'\n")
    (f / f"only_{v}.py").write_text("")
    (d / "docs").mkdir()
    (d / "docs" / "a.md").write_text(v)
    (d / "VERSION").write_text(v)
    return d


def python(d: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=d, env=ENV, capture_output=True, text=True, timeout=60)


def starts(d: Path) -> str:
    p = python(d, "run.py", "--no-browser")
    return p.stdout.strip() or p.stderr[-300:]


def after(d: Path) -> tuple:
    """(what runs, is it all of that version)"""
    out = starts(d)
    v = (d / "VERSION").read_text()
    return out, out == f"runs {v} {v}" and (d / "docs" / "a.md").read_text() == v and (d / "data" / "mine").read_text() == "mine" \
        and starts(d) == out and not (d / ".update" / "before").exists()


# ------------------------------------------------------------ files swapped
new, seen, n = tree(top / "new", "2"), set(), 0
while True:
    n += 1
    d = tree(top / "copy", "1")
    (d / "data").mkdir()
    (d / "data" / "mine").write_text("mine")
    p = python(d, "-c", CUT + f"sys.addaudithook(hook)\nguard.swap(Path({str(new)!r}), Path.cwd())", str(n))
    out, whole = after(d)
    seen.add(out)
    ok(f"swap cut off at step {n}: a whole version starts", whole and p.returncode in (0, 9), (out, p.stderr[-300:]))
    shutil.rmtree(d)
    if p.returncode != 9:
        break
ok("both ways out were there, the last one is the new version", seen == {"runs 1 1", "runs 2 2"} and out == "runs 2 2" and n > 20, (seen, n))

# ------------------------------------------------------------ git checkout killed half way
if shutil.which("git"):
    def git(*a) -> str:
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *a], cwd=d, capture_output=True, text=True, check=True).stdout

    d = top / "git"
    d.mkdir()
    git("init", "-q", "-b", "main")
    for v in ("1", "2"):
        for p in d.iterdir():
            if p.name != ".git":
                shutil.rmtree(p) if p.is_dir() else p.unlink()
        tree(d, v)
        (d / ".gitignore").write_text(".update/\ndata/\n")
        git("add", "-A")
        git("commit", "-qm", v)
        git("tag", f"v{v}")
    git("reset", "-q", "--hard", "v1")
    (d / "data").mkdir()
    (d / "data" / "mine").write_text("mine")
    HALF = CUT + """
real = guard._git
def cut(root, *a):
    if "checkout" not in a:
        return real(root, *a)
    (root / ".git" / "index.lock").write_text("")
    (root / "VERSION").write_text("2")
    (root / "filament_tool" / "version_a.py").write_text("v = '2'\\n")
    (root / "filament_tool" / "only_2.py").write_text("")
    (root / "filament_tool" / "guard.py").unlink()
    (root / "filament_tool" / "version_b.py").unlink()
    if sys.argv[2:]:
        raise ValueError("git: unable to write file")
    os._exit(9)
guard._git = cut
guard.checkout("v2", Path.cwd())
"""
    p = python(d, "-c", HALF, "0")
    out, whole = after(d)
    ok("git checkout cut off: the old version starts", whole and out == "runs 1 1" and p.returncode == 9, (out, p.stderr[-300:]))
    ok("nothing left over that would stop the next update", git("status", "--porcelain") == "" and git("symbolic-ref", "--short", "HEAD").strip() == "main", git("status", "--porcelain"))
    p = python(d, "-c", CUT + "guard.checkout('v2', Path.cwd())", "0")
    ok("the next one goes through", after(d) == ("runs 2 2", True) and git("status", "--porcelain") == "", (after(d), p.stderr[-300:]))
    (d / "filament_tool" / "only_1.py").write_text("somebody's own file")
    p = python(d, "-c", CUT + "guard.checkout('v1', Path.cwd())", "0")
    ok("git refuses: everything stays, also the file in its way", "git:" in p.stderr and after(d) == ("runs 2 2", True)
       and (d / "filament_tool" / "only_1.py").read_text() == "somebody's own file", p.stderr[-300:])
    (d / "filament_tool" / "only_1.py").unlink()
    (d / ".git" / "index.lock").write_text("")
    p = python(d, "-c", CUT + "guard.checkout('v1', Path.cwd())", "0")
    ok("git is at work there: nothing changes, its lock stays", "git:" in p.stderr and after(d) == ("runs 2 2", True) and (d / ".git" / "index.lock").exists(), p.stderr[-300:])
shutil.rmtree(top, ignore_errors=True)
done()
