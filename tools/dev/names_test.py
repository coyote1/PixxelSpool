"""Names that are used in a module but defined nowhere in it, e.g. a missing import. Python only says so when that line
runs, and there it can end up in a log as a warning. Scopes are not told apart, so it finds less than a real linter.
And names declared twice at the top level of the scripts in one bundle: they share one scope, the page would not load.

    python3 tools/dev/names_test.py
"""
import ast
import builtins
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def undefined(tree: ast.AST) -> list:
    have = set(dir(builtins)) | {"__file__", "__name__", "__doc__"}
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            have.add(n.name)
        elif isinstance(n, ast.arg):
            have.add(n.arg)
        elif isinstance(n, ast.Name) and not isinstance(n.ctx, ast.Load):
            have.add(n.id)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            have |= {(a.asname or a.name).split(".")[0] for a in n.names}
        elif isinstance(n, ast.ExceptHandler) and n.name:
            have.add(n.name)
    return [(n.lineno, n.id) for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id not in have]


bad = 0
for p in [*sorted((ROOT / "filament_tool").rglob("*.py")), *sorted((ROOT / "tools").rglob("*.py"))]:
    for line, name in undefined(ast.parse(p.read_text(encoding="utf-8"))):
        print(f"{p.relative_to(ROOT)}:{line}: {name} is not defined")
        bad += 1
STATIC = ROOT / "filament_tool" / "static"
for bundle, files in json.loads((STATIC / "bundles.json").read_text(encoding="utf-8")).items():
    seen: dict = {}
    for f in [f for f in files if f.endswith(".js")]:
        text = (STATIC / f).read_text(encoding="utf-8")
        for m in re.finditer(r"^(?:async )?(const|let|class|function\*?) +([\w$]+)((?:[^\n;{(\[]|\([^()\n]*\))*)", text, re.M):
            names = [m[2]] if m[1][:1] in "cf" and m[1] != "const" else [m[2], *re.findall(r", ([\w$]+)(?= =|,|$)", m[3])] if "=>" not in m[3] else [m[2]]
            for name in names:
                if seen.setdefault(name, f) != f:
                    print(f"{f}: {name} is declared in {seen[name]} as well ({bundle})")
                    bad += 1
print("ok" if not bad else f"{bad} found")
sys.exit(bool(bad))
