"""The pictures of "What's new": nothing is cut off in a tile."""
import re
from helper import ROOT, begin, done, ok

begin()
STATIC = ROOT / "filament_tool" / "static"
js = (STATIC / "js" / "news.js").read_text(encoding="utf-8")

# the question of the printer: the tile showed its message only up to the middle of the second button ("Abbre")
card = [int(x) for x in re.search(r"  answer: \(\) => `\$\{npGlass\((\d+), (\d+), (\d+), (\d+)", js).groups()]
crop = [int(x) for x in re.search(r'const NEWS_CROP = \{.*?answer: "(\d+) (\d+) (\d+) (\d+)"', js).groups()]
ok("the tile shows the whole message", crop[0] <= card[0] and crop[1] <= card[1] and crop[0] + crop[2] >= card[0] + card[2] and crop[1] + crop[3] >= card[1] + card[3], (crop, card))

done()
