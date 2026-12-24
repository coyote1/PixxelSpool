#!/usr/bin/env python3
"""Runs all tests at once and prints only what failed.

    python3 tests/run.py                   # everything: tests/test_*.py and the checks in tools/
    python3 tests/run.py queue scale       # only those with "queue" or "scale" in their name
    python3 tests/test_scale.py            # a single one works on its own as well

Needs the packages of requirements.txt (pyscard can be left out), no printer, no network and no browser. Every test is a process of
its own with its own data folder. Exit code 0: all good.
"""
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC = ROOT / "filament_tool" / "static"
LIMIT = 180         # seconds for one test
SKIP = "skipped: "

# the scripts of a bundle share one scope, so the bundle is checked as well as each file (which names the culprit)
JS = """const files = %s, bad = [];
for (const [name, code] of files) { try { new Function(code); } catch (e) { bad.push(name + ": " + e.message); } }
const said = bad.join("\\n") || "ok";
if (typeof process === "object") console.log(said);
said"""


def python(*args, code: str = ""):
    return [sys.executable, "-B", *args] if not code else [sys.executable, "-B", "-c", code]


def scripts(tmp: Path):
    """The syntax of the interface's scripts: node, or what macOS brings along."""
    tool = [shutil.which("node")] if shutil.which("node") else ["/usr/bin/osascript", "-l", "JavaScript"] if sys.platform == "darwin" else None
    if not tool:
        return SKIP + "needs node"
    files = [*sorted((STATIC / "js").glob("*.js")), *sorted((STATIC / "film").glob("*.js")), STATIC / "sw.js"]
    parts = [[str(f.relative_to(STATIC)), f.read_text(encoding="utf-8")] for f in files if f.is_file()]
    for name, of in json.loads((STATIC / "bundles.json").read_text(encoding="utf-8")).items():
        if name.endswith(".js"):
            parts.append([name, "".join((STATIC / f).read_text(encoding="utf-8") for f in of)])
    f = tmp / "syntax.js"
    f.write_text(JS % json.dumps(parts), encoding="utf-8")
    return [*tool, str(f)]


def updater(tmp: Path):
    """The updater against a fake GitHub made from this repository. It installs by itself on a Pi only: played on other systems."""
    if not (ROOT / ".git").exists() or not shutil.which("git"):
        return SKIP + "needs the git repository"
    f = ROOT / "tools" / "dev" / "update_test.py"
    if sys.platform.startswith("linux"):
        return python(str(f))
    src, line = f.read_text(encoding="utf-8"), '"import time\\nfrom filament_tool import updater\\n"'
    if src.count(line) != 1:
        return python(code="raise SystemExit('update_test.py has changed: adapt updater() in tests/run.py')")
    src = src.replace(line, '"import time\\nfrom filament_tool import updater, host\\nhost.KIND = \'pi\'\\n"')
    return python(code=f"exec(compile({src!r}, {str(f)!r}, 'exec'), {{'__name__': '__main__', '__file__': {str(f)!r}}})")


def jobs(tmp: Path) -> dict:
    """name -> command, or why it is skipped"""
    out = {f.stem: python(str(f)) for f in sorted((ROOT / "tests").glob("test_*.py"))}
    out |= {f"tools/{n}": python(str(ROOT / "tools" / n)) for n in ("i18n.py", "news.py", "thirdparty.py")}
    out |= {f"tools/dev/{f.name}": python(str(f)) for f in sorted((ROOT / "tools" / "dev").glob("*_test.py")) if f.name != "update_test.py"}
    here = importlib.util.find_spec("pyflakes")
    out["pyflakes"] = python("-m", "pyflakes", "filament_tool", "tools", "tests", "run.py") if here else SKIP + "not installed"
    out["tools/dev/update_test.py"] = updater(tmp)
    out["syntax of the scripts"] = scripts(tmp)
    return out


def problem(name: str, code: int, said: str) -> str:
    """"" when it is fine. A test has to get to its end, not only to end without an error."""
    if name.startswith("test_"):
        return "" if code == 0 and re.search(r"^\d+ checks, 0 failed$", said, re.M) else said or f"exit code {code}"
    if name == "syntax of the scripts":
        return "" if code == 0 and said.strip() == "ok" else said or f"exit code {code}"
    if name == "tools/thirdparty.py" and code:      # not every package is there on every system: those are left out
        rest = [x for x in said.splitlines() if x.startswith("  ") and not x.startswith("  not installed here")]
        return "\n".join(rest) if rest or "not installed here" not in said else ""
    if name == "tools/i18n.py" and code in (0, 1):      # unused: no harm. "every {0} week" is only used for 1
        return "\n".join(x for x in said.splitlines() if x.startswith("  ") and not x.startswith("  unused") and "every {0} week" not in x)
    return "" if code == 0 else said or f"exit code {code}"


def run(name: str, cmd, tmp: Path) -> tuple:
    if isinstance(cmd, str):
        return name, 0.0, cmd
    own = tmp / re.sub(r"\W", "_", name)
    (own / "data").mkdir(parents=True)
    env = {**os.environ, "TMPDIR": str(own), "TEMP": str(own), "TMP": str(own), "PIXXELSPOOL_DATA": str(own / "data"), "FILAMENT_MOCK": "1",
           "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
    if name == "tools/dev/update_test.py":
        env.pop("FILAMENT_MOCK")
    t = time.monotonic()
    try:
        r = subprocess.run(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=LIMIT)
        bad = problem(name, r.returncode, r.stdout.decode("utf-8", "replace"))
    except subprocess.TimeoutExpired as e:
        bad = (e.stdout or b"").decode("utf-8", "replace") + f"\nstopped after {LIMIT} s"
    shutil.rmtree(own, ignore_errors=True)
    return name, time.monotonic() - t, bad


def main() -> int:
    start, only = time.monotonic(), sys.argv[1:]
    with tempfile.TemporaryDirectory(prefix="pixxelspool-tests-", ignore_cleanup_errors=True) as d:
        tmp = Path(d).resolve()
        todo = {n: c for n, c in jobs(tmp).items() if not only or any(x in n for x in only)}
        with ThreadPoolExecutor(max(4, min(12, (os.cpu_count() or 2) * 2))) as pool:        # they mostly wait
            done = list(pool.map(lambda x: run(*x, tmp), todo.items()))
    failed = [x for x in done if x[2] and not x[2].startswith(SKIP)]
    for name, _, bad in failed:
        print(f"\n=== {name}\n" + "\n".join(bad.strip().splitlines()[-40:]))
    for name, _, why in done:
        if why.startswith(SKIP):
            print(f"{name} {why}")
    slow = max(done, key=lambda x: x[1], default=("", 0))
    print(f"{len(done)} tests, {len(failed)} failed, {time.monotonic() - start:.0f} s (longest: {slow[0]}, {slow[1]:.0f} s)")
    return 1 if failed or not done else 0


if __name__ == "__main__":
    sys.exit(main())
