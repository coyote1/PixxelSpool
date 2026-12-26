"""Moving a spool and swiping a card on the phone when something comes in between: a call or another app, a second finger, the page that
scrolls along, new data that draws anew what the finger touched. Runs the parts of tidy.js and stripcard.js that follow the finger
(node, or what macOS brings along)."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
JS = ROOT / "filament_tool" / "static" / "js"


def part(file, first, last):
    s = (JS / file).read_text()
    return s[s.index(first):s.index(last)]


CODE = """
var out = {}, on = {}, timers = [], frames = [], log = [], under = null, view = "storage", SORT = { on: false, ops: [] }, TIDY = null, panel = null, pick = null, deliv = null, batch = null, audit = null, FROZEN = false;
var hear = (all) => (n, f) => (all[n] = all[n] || []).push(f), tell = (all, n, e) => (all[n] || []).forEach((f) => f(e));
var classes = () => { const s = new Set(); return { add: (c) => s.add(c), remove: (c) => s.delete(c), contains: (c) => s.has(c) }; };
var document = { hidden: false, body: { classList: classes() }, addEventListener: hear(on), querySelectorAll: () => [], elementFromPoint: () => under }, addEventListener = () => {}, navigator = {}, innerHeight = 700, innerWidth = 400;
var DRAG = { matches: false }, busyForAsk = () => false, calmOn = () => true, tabbarOn = () => true, $ = (q) => (q === "header" ? { offsetHeight: 60 } : null), setTimeout = (f) => timers.push(f), clearTimeout = (t) => { if (t) timers[t - 1] = null; };
var requestAnimationFrame = (f) => frames.push(f), scrollBy = () => { log.push("scroll"); under = low; }, performance = { now: () => 0 }, drawStorage = () => {}, glide = () => () => {}, drawSortBar = () => {}, sortOpen = () => { SORT.on = true; };
var sortEnd = () => { SORT.on = false; log.push("ended"); }, sortDropOn = async () => { log.push("dropped"); };
var tile = (id) => ({ dataset: { spool: id }, isConnected: true, classList: classes(), getBoundingClientRect: () => ({ left: 0, top: 0, width: 40, height: 40 }), parentElement: { append() {} }, closest() { return this; },
  cloneNode: () => (air = { classList: classes(), style: {}, removeAttribute() {}, remove() {}, getBoundingClientRect: () => ({}) }) });
var air = null, a = tile("1"), high = tile("2"), low = tile("3"), finger = (x, y, id = 0) => ({ clientX: x, clientY: y, identifier: id }), ev = (list) => ({ target: a, touches: list, changedTouches: list, preventDefault() {} });
var later = () => { const t = timers; timers = t.map(() => null); t.forEach((f) => f && f()); }, step = () => { const t = frames; frames = []; t.forEach((f) => f()); };
%s
var lift = () => { tell(on, "touchstart", ev([finger(50, 300)])); later(); };
lift(); out.lifted = SORT.on && FROZEN; under = high; tell(on, "touchmove", ev([finger(50, 690)])); out.marked = high.classList.contains("dropok");
out.under = Math.abs(air.style.scale * +air.style.transform.split(",")[1].replace("px", "") - 390) < 1;
step(); out.follows = low.classList.contains("dropok") && !high.classList.contains("dropok");
document.hidden = true; tell(on, "visibilitychange"); out.away = !FROZEN && !SORT.on && log.join() === "scroll,ended"; document.hidden = false;
tell(on, "touchstart", ev([finger(50, 300)])); tell(on, "touchstart", ev([finger(50, 300), finger(120, 400, 1)])); later(); out.two = !SORT.on && !FROZEN;

(() => {
  let page = null, landing = null; const heard = {}, style = () => ({}), SR_READER = "~r", SR_SPOOL = "~s", px = String, S = {}, run = () => {}, stopAll = () => {}, askNear = () => null, noPage = () => { page = null; }, sideways = (x) => { at = x; };
  let at = 0, did = [], inside = true; const printersShown = () => [], beside = () => "p2", paged = (way, to) => { page = { way, to }; }, sideBack = () => { did.push("back"); at = 0; page = null; }, slideTo = () => { did.push("next"); at = 0; page = null; };
  const el = { cardbg: { style: style() }, inner: { style: style() }, dim: { style: style() }, card: { offsetHeight: 400, offsetWidth: 380, addEventListener: hear(heard), contains: () => inside } }, X = { shown: "p1", want: "p1", phone: () => true, away: () => did.push("closed"), openCard: () => did.push("opened") };
%s
  const head = (own) => ({ addEventListener: hear(own), scrollWidth: 0, clientWidth: 0, parentElement: null, closest: (q) => (q.includes(".schead") ? {} : null) }), getComputedStyle = () => ({});
  const go = (moves, end, redraw) => {
    const own = {}, t = head(own); did = []; inside = true; const send = (n, e) => { if (inside) tell(heard, n, e); tell(own, n, e); };
    const e = (x, y) => ({ target: t, touches: [finger(x, y)], cancelable: false });
    send("touchstart", e(300, 100)); moves.forEach(([x, y], i) => { if (redraw && i === moves.length - 1) inside = false; send("touchmove", e(x, y)); });
    if (end === "hidden") { document.hidden = true; tell(on, "visibilitychange"); document.hidden = false; send("touchend", { target: t, touches: [] }); } else send(end, { target: t, touches: [] });
    return did.join() + " " + at + " " + pull;
  };
  const side = [[280, 100], [200, 100], [100, 100]], below = [[300, 120], [300, 260], [300, 330]];
  out.swipe = go(side, "touchend"); out.call = go(side, "touchcancel"); out.app = go(side, "hidden"); out.drawn = go(side, "touchend", true);
  out.close = go(below, "touchend"); out.callDown = go(below, "touchcancel"); out.drawnDown = go(below, "touchend", true);
})();
out.end = "yes";
"""
code = CODE % (part("tidy.js", "// touch screens: hold a spool", '// "Move": a spool dragged'), part("stripcard.js", "  let pull = 0, drag = null;", '  el.card.addEventListener("pointerdown"'))
node = shutil.which("node")
if node:
    run, text = [node], "{" + code + "\nconsole.log(JSON.stringify(out)); }"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps('var out = {}; try {' + code + '} catch (e) { out.error = e + " line " + e.line; }')}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/broken.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", got.get("end") == "yes", got or r.stderr)
    for name, key in (("held long enough, the spool lifts off", "lifted"), ("the slot under the finger is marked", "marked"),
                      ("the spool, larger in the air, goes as far as the finger", "under"),
                      ("the page scrolls along under a finger that rests: the mark goes with it", "follows"),
                      ("another app comes to the front: the spool goes back, new data is shown again", "away"), ("two fingers lift nothing", "two")):
        ok(name, got.get(key) in (True, 1), got)
    for name, key, want in (("swiped far enough: the next card", "swipe", "next 0 0"), ("a call in the middle of it: this card stays", "call", "back 0 0"),
                            ("another app in the middle of it: this card stays", "app", "back 0 0"),
                            ("what the finger touched was drawn anew: the card still follows", "drawn", "next 0 0"),
                            ("pulled down far enough: closed", "close", "closed"), ("a call while it is pulled down: it stays open", "callDown", " 0 0"),
                            ("drawn anew while it is pulled down: closed all the same", "drawnDown", "closed")):
        ok(name, (got.get(key) or "").startswith(want), got)
done()
