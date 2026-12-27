"""The spool of the loading screen runs out: from the angle and the speed it has when the data arrives to the end of its turn, without
a jump, whenever that is. Runs the functions of boot.js (node, or what macOS brings along) and holds them against boot.css."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
STATIC = ROOT / "filament_tool" / "static"
js, css = (STATIC / "js" / "boot.js").read_text(), re.sub(r"/\*.*?\*/", "", (STATIC / "css" / "boot.css").read_text(), flags=re.S)
part = js[js.index("const WIND"):js.index("// a movement that waits")]

# every takeoff from the end of the rolling in to the third turn: what the browser would show, in steps of a hundredth
CODE = part + """
const curve = (easing) => { const [x1, y1, x2, y2] = easing.match(/-?[\\d.]+/g).map(Number), at = (u, a, b) => 3 * u * (1 - u) ** 2 * a + 3 * u * u * (1 - u) * b + u ** 3;
  return (p) => { let a = 0, b = 1; for (let i = 0; i < 50; i++) { const m = (a + b) / 2; if (at(m, x1, x2) < p) a = m; else b = m; } return at(a, y1, y2); }; };
const out = { wind: WIND, jump: 0, kick: 0, back: 0, end: 0, fast: 0, faster: 0, long: 0, short: 0, bad: [], css: 0 };
const wind = curve(`(${WIND.x1}, 0, ${WIND.x2}, 1)`);
for (let t = WIND.rolled; t < WIND.from + 3 * WIND.turn; t += 7) {
  const [angle, speed] = bootTurn(t), r = bootRest(t, 703), f = curve(r.easing), way = -360 - r.from, pos = (ms) => r.from + way * f(ms / r.ms);
  if (!/^cubic-bezier\\([\\d.]+, [\\d.]+, [\\d.]+, 1\\)$/.test(r.easing)) { out.bad.push([t, r.easing]); continue; }
  if (t > WIND.from) out.css = Math.max(out.css, Math.abs(angle + 360 * wind((t - WIND.from) % WIND.turn / WIND.turn)));
  out.jump = Math.max(out.jump, Math.abs(pos(0) - angle)); out.end = Math.max(out.end, Math.abs(pos(r.ms) + 360));
  out.kick = Math.max(out.kick, Math.abs(pos(1) - pos(0) - speed));
  let was = pos(0), top = 0; for (let i = 1; i <= 100; i++) { const now = pos(r.ms * i / 100), v = (was - now) / (r.ms / 100); out.back = Math.max(out.back, -v); top = Math.max(top, v); was = now; }
  out.fast = Math.max(out.fast, top); out.long = Math.max(out.long, r.ms); out.short = Math.max(out.short, 703 - r.ms);
}
"""
node = shutil.which("node")
if node:
    run, text = [node], CODE + "console.log(JSON.stringify(out));"
elif sys.platform == "darwin":
    run, text = ["/usr/bin/osascript", "-l", "JavaScript"], CODE + "JSON.stringify(out)"
else:
    run = None
if run:
    file = f"{DATA}/start.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", "wind" in got, r.stderr)
    ok("a curve every browser takes, also from a standstill", got["bad"] == [], got["bad"][:3])
    ok("the angle is the one of boot.css", got["css"] < .01, got["css"])
    ok("the angle does not jump", got["jump"] < .01, got["jump"])
    ok("the speed does not jump", got["kick"] < .02, got["kick"])
    ok("it never turns back", got["back"] < .001, got["back"])
    ok("it stops at the end of the turn", got["end"] < .01, got["end"])
    ok("it never hurries (the turn itself: 0.54 degrees per ms)", got["fast"] < .65, got["fast"])
    ok("it lands with the icon or up to 0.2 s later", got["short"] <= 0 and got["long"] <= 903, (got["short"], got["long"]))
    w = got["wind"]
    ok("boot.css and boot.js know the same times", f"bootturn {w['rolled'] / 1000:g}s".replace("0.", ".") in css
       and f"bootwind {w['turn'] / 1000:g}s cubic-bezier(.{w['x1'] * 10:g},0,.{w['x2'] * 10:g},1) {w['from'] / 1000:g}s" in css, w)

# switched off, or without motion: "the page appears without waiting", so before anything that waits for a calm moment
off = js.find("if (still()) return fade();")
ok("nothing flies: the page comes at once", 0 < off < js.index("let start = ") and off < js.index("requestAnimationFrame(look)"))

# Safari hands a movement to the display only without linear() and with its first and last picture named; else it waits for the page
ok("no springs written as linear()", "motion.S" not in js)
for name, body in re.findall(r"@keyframes (\w+) \{((?:[^{}]*\{[^{}]*\})*)", css):
    ok(f"{name}: first and last picture are named", name == "bootrise" or bool(re.search(r"(from|0%)[^{]*\{", body) and re.search(r"(to|100%) \{", body)), body)
late = [a for a in re.findall(r"boot\w+ [\d.]+s (?:cubic-bezier\([^)]*\) |ease-out |ease |linear )?[\d.]+s", css) if not a.startswith("bootwind")]
ok("nothing in it starts with a delay, only the turning", not late, late)
done()
