"""Safety net after an update on the Raspberry Pi: if the new version does not start, go back to the one before.

The updater arms it (data/update-guard.json) right before it restarts into the new version. run.py calls on_start()
before anything else is imported, the running app calls confirm() once it has run for a while. If the new version
is started for the third time without a confirm (it crashed twice and systemd keeps restarting it), the program
files of the old version come back, data/update-rollback.json records what happened and the process starts again as
the old version. The database is never touched (it was backed up before the update).

Only the Python standard library is used here, so a broken or missing package cannot block the way back.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

from . import host

ROOT = Path(__file__).resolve().parent.parent
GUARD = "update-guard.json"
RESULT = "update-rollback.json"
MAX_STARTS = 3          # the third start without a confirm goes back
CONFIRM_AFTER = 90      # seconds the new version has to run before it counts as working
KEEP = {"data", ".venv", "versionen", "archiv", "archiv-mac", ".update", ".git"}   # same as updater.KEEP


def _file(name: str) -> Path:
    return host.data_dir() / name


def _read(name: str) -> Optional[dict]:
    try:
        data = json.loads(_file(name).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _write(name: str, data: dict) -> None:
    """A full disk is no reason not to start: then it is not noted."""
    path = _file(name)
    tmp = path.with_suffix(".tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)
    except OSError as e:
        _say(f"{name} not written: {e}")
        _unlink(tmp)


def _unlink(path: Path) -> None:
    try:
        path.unlink()
    except OSError:
        pass


def _drop(name: str) -> None:
    _unlink(_file(name))


def _say(text: str) -> None:
    print(f"PixxelSpool update guard: {text}", file=sys.stderr, flush=True)


def _version_on_disk() -> str:
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def arm(old: str, new: str, method: str, auto: bool = False) -> None:
    """Called by the updater just before the restart into `new` (method "git" or "copy")."""
    _write(GUARD, {"from": old, "to": new, "method": method, "auto": auto, "starts": 0, "ts": time.time()})


def on_start() -> None:
    """First thing in run.py: count the start of a freshly updated version, go back after too many failed starts."""
    g = _read(GUARD)
    if not g:
        return
    if _version_on_disk() != g.get("to"):      # changed by hand in the meantime: nothing to watch any more
        _drop(GUARD)
        return
    g["starts"] = int(g.get("starts") or 0) + 1
    _write(GUARD, g)
    if g["starts"] < MAX_STARTS:
        return
    _say(f"version {g.get('to')} did not start, going back to {g.get('from')}")
    try:
        _restore(g)
    except Exception as e:      # keep starting the new version; the log shows why the way back failed
        _say(f"going back failed: {e!r}")
        _drop(GUARD)
        _write(RESULT, {"from": g.get("from"), "to": g.get("to"), "ts": time.time(), "ok": False, "error": str(e)[:300], "seen": False})
        return
    _drop(GUARD)
    _write(RESULT, {"from": g.get("from"), "to": g.get("to"), "ts": time.time(), "ok": True, "seen": False})
    os.execv(sys.executable, [sys.executable] + sys.argv)     # start again, now as the old version


def _restore(g: dict) -> None:
    old = str(g.get("from") or "")
    new_req = _bytes(ROOT / "requirements.txt")
    if g.get("method") == "git":
        checkout(f"v{old}", ROOT)
    else:
        src = ROOT / "versionen" / f"v{old}"
        if not (src / "filament_tool" / "main.py").exists():
            raise RuntimeError(f"no saved copy of v{old}")
        swap(src, ROOT)
    old_req = _bytes(ROOT / "requirements.txt")
    if old_req and old_req != new_req:      # best effort: the packages of the old version
        try:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r",
                            str(ROOT / "requirements.txt")], capture_output=True, timeout=900)
        except (OSError, subprocess.SubprocessError) as e:
            _say(f"packages of the old version could not be installed: {e!r}")


# ------------------------------------------------------------------ changing the program files
# While they are changed, .update/before holds what it takes to get back. It appears and goes in one step; found at a
# start, the change was cut off (power cut): run.py calls put_back() before anything else.

def _stage(root: Path) -> Path:
    stage = root / ".update" / "stage"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir(parents=True)
    return stage


def _begin(root: Path) -> Path:
    getattr(os, "sync", lambda: None)()     # what was copied is on the card before anything is moved
    before = root / ".update" / "before"
    (root / ".update" / "stage").rename(before)
    return before


def _settle(root: Path) -> None:
    getattr(os, "sync", lambda: None)()
    gone = root / ".update" / "gone"
    shutil.rmtree(gone, ignore_errors=True)
    (root / ".update" / "before").rename(gone)
    shutil.rmtree(gone, ignore_errors=True)


def swap(src: Path, root: Path, then=None) -> None:
    """The program in src takes the place of the one in root; as it was on any failure. then: belongs to it, a failure too."""
    ours = lambda d: [p for p in sorted(d.iterdir()) if p.name not in KEEP and not p.name.startswith(".")]     # data/, .venv/ ... stay
    stage, ready = _stage(root), root / ".update" / "ready"
    shutil.rmtree(ready, ignore_errors=True)
    ready.mkdir()
    try:
        for p in ours(src):         # copied before anything is moved: on a full disk the program stays whole
            if p.is_dir():
                shutil.copytree(p, ready / p.name)
            else:
                shutil.copy2(p, ready / p.name)
                if (root / p.name).is_file():
                    shutil.copy2(root / p.name, stage / p.name)
        before = _begin(root)
        try:
            for p in sorted(ours(ready), key=lambda p: p.name == "run.py"):     # last: until then the one here can put back
                dst = root / p.name
                if dst.is_dir() or p.is_dir() and dst.exists():
                    dst.rename(before / p.name)
                os.replace(p, dst)      # a file in one step, run.py is never missing
            if then:
                then()
        except Exception:
            put_back(root)
            raise
    except Exception:
        for d in (stage, ready):
            shutil.rmtree(d, ignore_errors=True)
        raise
    _settle(root)
    shutil.rmtree(ready, ignore_errors=True)


def _git(root: Path, *args: str) -> str:
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=120,
                       env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    if p.returncode != 0:
        raise ValueError("git: " + ((p.stderr or p.stdout or "").strip().splitlines()[-1:] or ["?"])[0][:200])
    return p.stdout


def _locks(root: Path) -> list:
    return [root / _git(root, "rev-parse", "--git-path", n).strip() for n in ("index.lock", "HEAD.lock")]


def checkout(tag: str, root: Path, then=None) -> None:
    """The same for an install made with git clone (its files are unchanged, see updater._run_git)."""
    if _locks(root)[0].exists():        # somebody works with git here: it says so itself and changes nothing
        _git(root, "checkout", "--quiet", tag)
    try:
        now = _git(root, "symbolic-ref", "--short", "-q", "HEAD").strip()
    except ValueError:
        now = _git(root, "rev-parse", "HEAD").strip()
    added = _git(root, "diff", "--name-only", "--no-renames", "--diff-filter=A", "-z", "HEAD", tag).split("\0")
    stage = _stage(root)
    (stage / "filament_tool").mkdir()
    for name in ("__init__.py", "guard.py", "host.py"):        # enough for put_back(), whatever is missing in root
        shutil.copy2(root / "filament_tool" / name, stage / "filament_tool" / name)
    (stage / "git.json").write_text(json.dumps({"back": now, "added": [n for n in added if n and not (root / n).exists()]}), encoding="utf-8")
    _begin(root)
    try:
        _git(root, "-c", "advice.detachedHead=false", "checkout", "--quiet", tag)
        if then:
            then()
    except Exception:
        put_back(root)
        raise
    _settle(root)


def put_back(root: Path) -> None:
    """The program as it was before a change that did not get to its end. Cut off itself, it starts again."""
    before = root / ".update" / "before"
    if (before / "git.json").exists():
        g = json.loads((before / "git.json").read_text(encoding="utf-8"))
        for p in _locks(root) + [root / n for n in g["added"]]:     # (git does not overwrite files it does not know)
            p.unlink(missing_ok=True)
        _git(root, "-c", "advice.detachedHead=false", "checkout", "--quiet", "--force", g["back"])
    else:
        for p in sorted(before.iterdir()):
            dst, half = root / p.name, root / ".update" / "half"
            if dst.is_dir() or p.is_dir() and dst.exists():
                shutil.rmtree(half, ignore_errors=True)
                dst.rename(half)
            os.replace(p, dst)
        shutil.rmtree(root / ".update" / "half", ignore_errors=True)
    _settle(root)


def _bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except OSError:
        return b""


def confirm(version: str) -> Optional[dict]:
    """The running version works: drop the guard. Returns the guard (with "auto") if one was confirmed."""
    g = _read(GUARD)
    if not g or g.get("to") != version:
        return None
    _drop(GUARD)
    return g


def rollback_result() -> Optional[dict]:
    """What the last automatic way back did (or None)."""
    return _read(RESULT)


def mark_seen() -> None:
    r = _read(RESULT)
    if r and not r.get("seen"):
        r["seen"] = True
        _write(RESULT, r)


def went_back(old: str, skip: str) -> None:
    """Somebody went back to `old` by hand: recorded like a way back of the guard, so that `old` does not install the
    security release `skip` again by itself (earlier versions read this file too)."""
    _write(RESULT, {"from": old, "to": skip, "ts": time.time(), "ok": True, "seen": True, "manual": True})


def failed_version() -> str:
    """The version that had to be rolled back or was left by hand: automatic security updates skip it."""
    r = _read(RESULT)
    return str(r.get("to") or "") if r else ""
