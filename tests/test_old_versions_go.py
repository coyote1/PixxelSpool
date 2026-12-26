"""Every update leaves a copy of the program for going back. Those older than the ones offered go, else a small card fills up over
the years; the ones offered and the one the update guard goes back to stay."""
import shutil
import tempfile
from pathlib import Path

from helper import done, ok
from filament_tool import updater

root = Path(tempfile.mkdtemp())
updater.ROOT, updater.WORK, updater.VERSIONS = root, root / ".update", root / "versionen"
updater.git_checkout, updater._backup_db = lambda: False, lambda *a: None
updater.db.for_older_version = updater._going_back = updater._finish = lambda *a, **k: None
updater._download_verified = lambda label: label


def tree(d: Path, ver: str) -> Path:
    (d / "filament_tool").mkdir(parents=True)
    (d / "filament_tool" / "main.py").write_text(ver)
    (d / "VERSION").write_text(ver)
    return d


updater._safe_extract = lambda blob, to: tree(to, blob.lstrip("v"))
there = lambda: sorted((p.name for p in updater.VERSIONS.iterdir()), key=updater._ver)


def update(to: str, now: str, source: str = "github") -> None:
    updater.__version__ = now
    updater._job.clear()
    updater._run(source, to, None)
    ok(f"{now} to {to}: done", (root / "VERSION").read_text() == to.lstrip("v"), updater._job)


tree(root, "1.0.0")
(updater.VERSIONS / "my notes").mkdir(parents=True)
for i in range(1, 16):
    update(f"v1.{i}.0", f"1.{i - 1}.0")
shutil.rmtree(updater.VERSIONS / "my notes")       # not a version: it stayed until here
updater.__version__ = "1.15.0"
ok("the twelve offered are there, no more", there() == [f"v1.{i}.0" for i in range(3, 15)] == updater.local_versions()[::-1], there())
update("v1.3.0", "1.15.0", "v1.3.0")
ok("going back to the oldest takes none away", there() == [f"v1.{i}.0" for i in range(3, 16)], there())
update("v1.16.0", "1.3.0")
ok("the version left just now stays, the guard may need it", "v1.3.0" in there() and len(there()) == 13, there())
shutil.rmtree(root, ignore_errors=True)
done()
