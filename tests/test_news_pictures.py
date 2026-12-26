"""The pictures of "What's new": nothing is cut off in a tile, and with less motion the picture still shows what the topic is about."""
import re
from helper import ROOT, begin, done, ok

begin()
STATIC = ROOT / "filament_tool" / "static"
js = (STATIC / "js" / "news.js").read_text(encoding="utf-8")
css = (STATIC / "css" / "news.css").read_text(encoding="utf-8")

# the question of the printer: the tile showed its message only up to the middle of the second button ("Abbre")
card = [int(x) for x in re.search(r"  answer: \(\) => `\$\{npGlass\((\d+), (\d+), (\d+), (\d+)", js).groups()]
crop = [int(x) for x in re.search(r'const NEWS_CROP = \{.*?answer: "(\d+) (\d+) (\d+) (\d+)"', js).groups()]
ok("the tile shows the whole message", crop[0] <= card[0] and crop[1] <= card[1] and crop[0] + crop[2] >= card[0] + card[2] and crop[1] + crop[3] >= card[1] + card[3], (crop, card))

# the clock that helps to put spools back: without motion it stood on one color, a field of orange dots
calm = [r for r in css.split("}") if "clockback" in r and ".np-v2" in r and "opacity: 1" in r]
ok("without motion the clock shows the slot", any(":root.calm" in r for r in calm) and re.search(r'prefers-reduced-motion: reduce\) \{ \[data-np="clockback"\]', css), calm)
done()
