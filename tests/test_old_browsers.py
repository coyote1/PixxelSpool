"""All scripts are sent as one file: a pattern an older browser cannot read would stop the whole page there."""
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
done()
