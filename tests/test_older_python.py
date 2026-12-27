"""The program and its tests can be read by Python 3.11 (Raspberry Pi OS Bookworm). Python 3.12 allows more inside an f-string than
the versions before: the same quotes again, a backslash or a comment. The others stop there with a syntax error, for the
program that means it does not start."""
import ast
import tokenize
from pathlib import Path

from helper import ROOT, done, ok


def newer(text: str) -> list:
    """Lines only Python 3.12 can read"""
    ast.parse(text, feature_version=(3, 11))
    bad, inside = [], []
    for t in tokenize.generate_tokens(iter(text.splitlines(True)).__next__):
        kind, mark = tokenize.tok_name[t.type], t.string.lstrip("rRbBfFuU")
        if kind == "FSTRING_END":
            inside.pop()
        elif kind == "FSTRING_START" or inside and kind == "STRING":
            if any(q in mark if len(q) == 1 else mark.startswith(q) for q in inside) or inside and "\\" in t.string:
                bad.append(t.start[0])
            if kind == "FSTRING_START":
                inside.append(mark)
        elif inside and (kind == "COMMENT" or kind == "NL" and len(inside[0]) == 1):
            bad.append(t.start[0])
    return bad


if hasattr(tokenize, "FSTRING_START"):      # before 3.12 reading the files is the test
    for line in ('f"{x["a"]}"', 'f"{f"{x}"}"', "f\"{'\\n'.join(x)}\"", "f'''{x['''a''']}'''"):
        ok(f"found: {line}", newer(line + "\n"))
for line in ("f\"{x['a']}\"", 'f"""{x["a"]}"""', "f\"{x}\\n{f'{y}'}\""):
    ok(f"fine: {line}", not newer(line + "\n"))
files = [ROOT / "run.py", *(f for d in ("filament_tool", "tests", "tools", "windows", "macos") for f in sorted((ROOT / d).rglob("*.py")))]
ok("all files", len(files) > 300, len(files))
for f in files:
    try:
        lines = newer(f.read_text(encoding="utf-8"))
    except SyntaxError as e:
        lines = [e.lineno]
    if lines:
        ok(f"{Path(f).relative_to(ROOT)} can be read by Python 3.11", False, lines)
done()
