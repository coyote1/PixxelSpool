"""What stops the whole page in some browsers: a pattern an older one cannot read (all scripts are sent as one file), a
length they do not know (an invoice for an order was read without the order, and without the amount charged), and a
container query on the tiles of the storage, with which Chrome 156 crashed when fitCabs measured them in a new width."""
import glob
import os
import re

from helper import begin, done, ok

begin()
root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "filament_tool", "static")
files = glob.glob(os.path.join(root, "js", "*.js")) + [os.path.join(root, "index.html")]
ok("the scripts are found", len(files) > 50, len(files))
for f in files:
    with open(f, encoding="utf-8") as fh:
        hits = [n for n, line in enumerate(fh, 1) if re.search(r"\(\?<[!=]", line)]
    ok(f"{os.path.basename(f)}: no lookbehind (Safari before 16.4)", not hits, hits)
    with open(f, encoding="utf-8") as fh:
        text = fh.read()
    hits = [n for n in re.findall(r"\b(\w+) = new URLSearchParams\(", text) if re.search(rf"\b{n}\.size\b", text)]
    ok(f"{os.path.basename(f)}: the address is not asked for its size (Safari before 17)", not hits, hits)
for f in glob.glob(os.path.join(root, "css", "*.css")):
    with open(f, encoding="utf-8") as fh:
        css = re.sub(r"/\*.*?\*/", "", fh.read(), flags=re.S)
    hits = [sel.strip() for sel, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css) if re.search(r"\bcontainer(-type)?\s*:", body) and re.search(r"\.slot\b", sel)]
    ok(f"{os.path.basename(f)}: no container on the tiles of the storage", not hits, hits)
done()
