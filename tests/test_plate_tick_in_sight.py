"""Starting a print from the phone: "Start print" stays locked until "The build plate is empty" is ticked. The buttons stick to the
bottom of the window, so the tick has to stick above them, else nobody sees what the locked button waits for."""
import re
from helper import ROOT, done, ok

css = (ROOT / "filament_tool" / "static" / "css" / "printview.css").read_text()
phone = "".join(re.findall(r"@media \(max-width: 700px\) \{\n(.*?)\n\}", css, re.S))
rule = re.search(r"\.reprintdlg \.rpempty \{([^}]*)\}", phone)
ok("on phones the tick sticks above the buttons", rule and "position: sticky" in rule[1] and re.search(r"bottom: \d+px", rule[1]), rule and rule[1])
ok("nothing shines through it", rule and "transparent" not in rule[1] and "var(--card)" in rule[1], rule and rule[1])
js = (ROOT / "filament_tool" / "static" / "js" / "printagain.js").read_text()
ok("the button still waits for it", re.search(r"okBtn\.disabled = [^;]*!st\.empty", js) and 'class="check rpempty"' in js)
done()
