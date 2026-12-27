"""The phone in Safari: what must not jump, stay behind or be covered. Runs the parts of the page that decide it (node, or what macOS
brings along)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
STATIC = ROOT / "filament_tool" / "static"


def part(file, first, last):
    s = (STATIC / file).read_text(encoding="utf-8")
    i = s.index(first)
    return s[i:s.index(last, i)]


def js(name, code):
    """what the code left in out; None where there is nothing to run it with"""
    node, file = shutil.which("node"), f"{DATA}/{name}.js"
    if node:
        run, text = [node], "var out = {}; process.on('exit', () => console.log(JSON.stringify(out)));{" + code + "\n}"      # at the end: a part may wait
    elif sys.platform == "darwin":
        run = ["/usr/bin/osascript", "-l", "JavaScript"]
        text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps('var out = {}; try {' + code + '} catch (e) { out.error = e + " line " + e.line; }')}); JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
    else:
        return None
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    return json.loads(r.stdout or "{}") or {"error": r.stderr}


# the card of a printer closes: the green frame around the slot in use goes at once, it does not stand on the page while the card shrinks
got = js("card", """
var set = new Set(["going"]), X = { turn: 1 }, S = { fly: { duration: 1 } }, later = () => {}, one = () => null;
var el = { card: { classList: { add: (c) => set.add(c), remove: (c) => set.delete(c), toggle: (c, on) => (on ? set.add(c) : set.delete(c)) } } };
""" + part("js/stripcard.js", "  const flight = ", "  X.stopAll = ") + """
flight(1, true); out.opens = set.has("going"); flight(1, false); out.closes = set.has("going");
""")
if got is not None:
    ok("closing, the frame leaves; opening, it comes", not got.get("opens") and got.get("closes"), got)

# the search in the bar at the top: Safari on the iPhone moved the page when it got the focus
got = js("search", """
var hear = {}, field = { addEventListener: (n, f) => (hear[n] = f), focus: (o) => { how = o; } }, how = null, stopped = 0, phone = true;
var $ = () => field, isIOS = () => phone, document = { activeElement: null }, e = { target: field, preventDefault: () => stopped++ };
""" + part("js/search.js", '$("#q").addEventListener("mousedown"', "// clearing the search") + """
hear.mousedown(e); out.still = stopped === 1 && how.preventScroll === true;
document.activeElement = field; hear.mousedown(e); out.caret = stopped === 1; document.activeElement = null; phone = false; hear.mousedown(e); out.others = stopped === 1;
""")
if got is not None:
    ok("the page stays where it is", got.get("still"), got)
    ok("a second tap places the cursor, other browsers do as before", got.get("caret") and got.get("others"), got)

# "Back to what's new": the card of the printer that a topic opened goes, else it lies over the place the next topic leads to
got = js("news", """
var did = [], pill = { remove() {}, onclick: null }, $ = () => pill, L = (t) => t, esc = L, document = { body: { insertAdjacentHTML() {} } };
var closeWins = () => did.push("windows"), strip = { away: () => did.push("card") }, newsWindow = (r, seen, i) => did.push("news " + i), seen = () => did.push("seen");
const tap = (which) => pill.onclick({ target: { closest: (q) => q === "button" || q === which } });
""" + part("js/news.js", "function newsReturn(", "// used before 1.2") + """
newsReturn({}, seen, 3); tap("[data-upre]"); out.back = did.join(); did = []; newsReturn({}, seen, 3); tap("[data-upx]"); out.closed = did.join();
""")
if got is not None:
    ok("back to what's new: window and card go first", got.get("back") == "windows,card,news 3", got)
    ok("the button closed: what is open stays", got.get("closed") == "seen", got)

# the bar with the printers shrinks while the page scrolls: justify-content has no way in between, the rings jumped by 28 px
rules = [r for r in (STATIC / "css" / "strip.css").read_text(encoding="utf-8").split("}") if "tabmin" in r and ".srprinter" in r]
ok("the rings glide to the middle", rules and not any("justify-content" in r for r in rules) and any("flex-grow: 1" in r for r in rules), rules)

# start at a set time: a note makes the window higher, that lifted the wheels under the finger
got = js("plan", """
var timers = [], setTimeout = (f) => timers.push(f), clearTimeout = (n) => { timers[n - 1] = null; }, turned = 0, box = { offsetHeight: 0, marginTop: "0px" }, shown = "", L = (t) => t, esc = (t) => t, PLAN_ICO = {};
var q = (s) => { if (s === ".plannotes") return box; throw "rest"; }, setHtml = (el, h) => { shown = h; el.offsetHeight = 50 * h.split("notecard").length - 50; }, getComputedStyle = (e) => e, motion = { C: {}, run: () => turned++ };
var planProblem = () => "wrong spool", dry = { problem: {} }, note = "", gone = false, noteT = null, say = () => { try { drySay(); } catch (e) { if (e !== "rest") throw e; } };
""" + part("js/queue.js", "  const noteSay = ", "    const box = q(") + """};
say(); out.first = shown.includes("wrong spool") && !turned;
note = "over already"; gone = true; say(); say(); out.waits = !shown.includes("over already") && timers.filter(Boolean).length === 1;
timers.filter(Boolean)[0](); out.one = shown.includes("over already") && !shown.includes("wrong spool");
note = "still printing"; gone = false; noteSay(); out.moves = turned === 1;
""")
if got is not None:
    ok("the window opens with its notes", got.get("first"), got)
    ok("while the wheels turn the notes stay as they are", got.get("waits"), got)
    ok("a time that is over needs no other note", got.get("one"), got)
    ok("another height comes in one movement", got.get("moves"), got)

# a window with a search and the keyboard: what is found stood behind the button
got = js("found", """
var stuck = () => 60, foot = 100, at = { type: "", getBoundingClientRect: () => ({ top: 200, bottom: 240 }) }, b, box = { scrollTop: 0, getBoundingClientRect: () => ({ top: 0, bottom: 360 }) }, r;
var go = (type) => { at.type = type; box.scrollTop = 0; b = box.getBoundingClientRect(); r = at.getBoundingClientRect(); const head = 60;
""" + part("js/dialogs.js", "    const low = r.bottom + 12", "  };\n  const soon = ") + """
  return 200 - box.scrollTop; };
out.search = go("search"); out.text = go("text");
""")
if got is not None:
    ok("the search stands right under the title", 50 <= (got.get("search") or 0) <= 64, got)
    ok("any other field stays where it can be seen", got.get("text") == 200, got)

# What's new: Safari drew the ring of the keyboard after a tap and where the window opens on its own
got = js("ring", "var document = { activeElement: { matches: () => false } }, dlg = 0;" + part("js/news.js", "const keys = document", "    const shown = ask(") + "out.tap = quiet(false); out.key = quiet(true); out.alone = quiet(keys);")
if got is not None:
    ok("a tap leaves no ring, the keyboard gets it", (got.get("tap") or {}).get("focusVisible") is False and "focusVisible" not in got.get("key", {}) and got.get("alone") == got.get("tap"), got)
news = (STATIC / "js" / "news.js").read_text(encoding="utf-8")
ok("every way through the window asks for it", news.count(".focus(quiet(") == 3 and ".focus({ preventScroll: true })" not in news[news.index("const quiet") if "const quiet" in news else news.index("const shown = ask("):news.index("function newsReturn")])

# its tile with the phone: on a phone of 390 px it is 316 px wide, its picture up to 250 px high and set to its right edge.
# The arrow (6 px wide, 14 px from the edge) stands beside the drawn phone
css = (STATIC / "css" / "newslayout.css").read_text(encoding="utf-8")
left, wide = (int(x) for x in re.search(r"\.nlphone \{ position: absolute; left: (\d+)px;.*?width: (\d+)px", css).groups())
ok("the phone does not cover the arrow", all((1000 - left - wide) * h / 500 > 14 + 6 + 2 for h in (180, 236, 250)), (left, wide))

# low window: the strip of the printers scrolls. The mark behind the open one stood out below it and came after the finger
got = js("mark", "var opts = [], X = { want: 'a', phone: () => false, folded: () => true, button: () => ({ offsetHeight: 81, offsetTop: 114 }) }, m = { style: { set transition(v) { opts.push(v); } } }, el = { list: { scrollTop: 60, classList: { toggle: () => {} } }, mark: m };"
         + part("js/strip.js", "X.mark = ", "  // wide: beside its button") + "X.mark(); opts = []; X.mark(true); out.scroll = opts; opts = []; X.mark(); out.other = opts; out.at = m.style.transform;")
if got is not None:
    ok("it scrolls with its printer and slides only to another one", got.get("scroll") == ["opacity .22s", ""] and got.get("other") == [""] and got.get("at") == "translateY(54px)", got)
strip = (STATIC / "js" / "strip.js").read_text(encoding="utf-8")
ok("it ends where the strip ends", "el.back.append(el.mark)" in strip and "X.mark(true), { passive" in strip and re.search(r"\.srback \{[^}]*overflow: clip", (STATIC / "css" / "strip.css").read_text(encoding="utf-8")))

# the last tile of the orders is a menu, whose smaller padding moved its picture and its text by 4 px
css = (STATIC / "css" / "printview.css").read_text(encoding="utf-8")
ok("its text stands in line with the others", re.search(r"\n\.jobtiles \.findbtn \{[^}]*padding-inline: 16px", css))

# Live in 3D: the slider came with the print, the window grew by 47 px and all of it moved up
ok("the slider has its place from the start", ".live3ddlg .v3dbar[hidden] { display: flex !important; visibility: hidden; }" in css and '<span class="sub">&nbsp;</span>' in (STATIC / "js" / "viewer3d.js").read_text(encoding="utf-8"))

# the notifications on a phone: their panel ended behind the bar with the printers
css = (STATIC / "css" / "strip.css").read_text(encoding="utf-8")
ok("the panel ends above the bar", re.search(r"\.bellbody \{ max-height: min\([^;]*var\(--headh, 64px\) - var\(--bar\)", css[css.index("---- phones"):]))

# a phone on its side: title and button left 77 px between them, the wheels for the time are 180 px high
css = (STATIC / "css" / "sheets.css").read_text(encoding="utf-8")
ok("the title scrolls away there", re.search(r"max-height: 400px\) \{ \.dlg\.orderdlg > h3 \{ position: static", css))

# the reserve beside an open spool (phone on its side): a long color name pushed the number over the edge of its card
css = (STATIC / "css" / "looks.css").read_text(encoding="utf-8")
ok("a long name breaks", re.search(r"#overflow \.shelf \.chip \{[^}]*overflow-wrap: anywhere", css) and re.search(r"#overflow \.shelf > b \.sub \{[^}]*white-space: nowrap", css))

# from the home screen of an iPhone in dark: iOS blurs what lies right below the status bar, logo and bell were smeared. It reports the mode
# of the manifest (fullscreen), the rule only knew standalone
css, man = (STATIC / "css" / "timelapse.css").read_text(encoding="utf-8"), json.loads((STATIC / "manifest.json").read_text(encoding="utf-8"))
rule = re.search(r"@media ([^{]*)\{ @supports \(-webkit-touch-callout: none\) \{ header \{ padding-top", css)
ok("the head starts below the blur in every mode of the app", rule and all(f"(display-mode: {m})" in rule[1] for m in {man["display"], "standalone", *man.get("display_override", [])}), rule and rule[1])
# there a page shorter than the screen (options, System) lifted the bar at the bottom by up to 47 px
ok("the bar at the bottom stands at the same place on a short page", rule and css[rule.end():].split("/*")[0].count("html { min-height: 100lvh; } } }") == 1)

# access code of a printer, token, password of the network drive and the clock: on the iPhone "Use strong password?" came instead of the
# keyboard, its button put a made-up password into the field
js_all = {f: (STATIC / "js" / f).read_text(encoding="utf-8") for f in ("push.js", "clock.js")}
ok("iOS offers no new password for the secret of another device", 'const PW_OTHER = isIOS() ? "off" : "new-password";' in js_all["push.js"]
   and '["#bbCode", "#haToken"]) $(id).autocomplete = PW_OTHER' in js_all["push.js"]
   and all(re.search(rf'"{i}"[^>]*autocomplete="\$\{{PW_OTHER\}}"', js_all[f]) for i, f in (("ofPass", "push.js"), ("ngPass", "clock.js"))))

# the setup on the iPhone: the access code of the printer was typed behind the keyboard, only windows went above it
dlg, wizcss = (STATIC / "js" / "dialogs.js").read_text(encoding="utf-8"), (STATIC / "css" / "wizard.css").read_text(encoding="utf-8")
got = js("wizkeys", """var css = {}, cls = { on: false }, F = { t: 638, b: 674 }, box = { scrollTop: 0, contains: () => true, getBoundingClientRect: () => ({ top: 60, bottom: 369 }) };
  var el = { hidden: false, offsetHeight: 699, getBoundingClientRect: () => ({ top: -112 }), style: { setProperty: (k, v) => { css[k] = v; }, removeProperty: (k) => { delete css[k]; } },
    classList: { contains: () => cls.on, toggle: (c, v) => { cls.on = v; } } };
  var $ = (q) => q === "#wizard" ? el : box, top = null, winTop = () => top, KEYBAR = 64, winField = () => true, wizMore = () => {};
  var document = { activeElement: { getBoundingClientRect: () => ({ top: F.t - box.scrollTop, bottom: F.b - box.scrollTop }) } };
""" + part("js/dialogs.js", "const setup = (v) => {", "  const set = () => {") + """
  setup({ height: 369, top: 0, scale: 1 }); out.css = { ...css }; out.on = cls.on; out.field = F.b - box.scrollTop; out.top = F.t - box.scrollTop;
  setup({ height: 699, top: 0, scale: 1 }); out.after = Object.keys(css).length + (cls.on ? 1 : 0);
  top = {}; setup({ height: 369, top: 0, scale: 1 }); out.below = cls.on;""") if "const setup = (v) => {" in dlg else {}
if got is not None:
    ok("the setup fills what the keyboard leaves", got.get("css") == {"--wt": "112px", "--wh": "369px", "--wk": "64px"} and got.get("on") and "#wizard.typing .wizbox { height: var(--wh); }" in wizcss, got)
    ok("its field stands in sight, with room for the next one", 60 < got.get("top", 0) and got.get("field", 999) <= 369 - 64 - 59, got)
    ok("without the keyboard and under a window it is as before", got.get("after") == 0 and got.get("below") is False, got)

# iOS scrolls a window once more after the last event of the keyboard: half of the layer number lay under "Save"
ok("looked at once more when the keyboard stands", "late = setTimeout(soon, 400)" in dlg and 'of.addEventListener("resize", again' in dlg and 'addEventListener("focusin", again)' in dlg)

# the explanation behind an i-sign: a tap with the keyboard open closed the keyboard, the page moved, and that closed the explanation again
units, hlp = (STATIC / "js" / "units.js").read_text(encoding="utf-8"), (STATIC / "js" / "help.js").read_text(encoding="utf-8")
ok("the explanation survives the keyboard going away", "performance.now() < ihelpKeys) ihelpPlace(); else ihelpClose();" in units and "ihelpKeys = keysUp() ?" in hlp)

# the setup on an iPhone in Safari: what came out of "Test connection and save" stood under the button, below the edge. Wrong code, wrong
# address: it looked as if the button did nothing
dev = (STATIC / "js" / "devices.js").read_text(encoding="utf-8")
save = dev[dev.index('$("#bbSave").onclick'):].split("\n};")[0]
ok("the result of the connection test comes into view", '$("#bbOut").scrollIntoView({ block: "nearest"' in save.rsplit("$(\"#bbOut\").innerHTML", 1)[1]
   and "#wizbody #bbOut { scroll-margin-bottom:" in wizcss)

# there the first storage is open from the start, its question below the edge. "Tap to set it up" closed it
got = js("ced", """var did = [], cedShow = () => did.push("show"), cedToggle = (id) => did.push("toggle " + id), cedMore = new Set();
  const tile = (cls, id) => ({ dataset: { ced: id }, matches: (q) => q === ".cedtile.todo.on" && cls === "cedtile todo on" });
  const all = [tile("cedtile todo on", "c0"), tile("cedtile todo", "c1"), tile("cedtile on", "c2"), tile("cedclose", "c0")];
""" + part("js/storageedit.js", "function cedBind(box) {", "let cabDraft") + """
  cedBind({ querySelectorAll: (q) => (q.startsWith("[data-ced]") ? all : []) }); all.forEach((b) => b.onclick()); out.did = did;""")
if got is not None:
    ok("a tap on it leads to the question, every other tile folds as before", got.get("did") == ["show", "toggle c1", "toggle c2", "toggle c0"], got)

# "PixxelSpool on your phone" sends to the phone while the setup still stands at that step: the page there, and the app from the home screen,
# began with "Welcome", step 1
got = js("phoneready", """var log = [], done = false, wiz = { phone: "home" }, SET = () => ({ setup_done: done }), hostKind = () => "mac", remoteSt = null, tr = (x) => x, drawWizPhone = () => log.push("drawn " + (wiz.phoneLink ? "with" : "without") + " address");
  var api = (p) => { log.push(p); if (p === "api/setup/done") done = true; return Promise.resolve({ url: "x" }); };
""" + part("js/wizard.js", "const wizPhoneReady", "const linkify") + """
  loadPhoneLink().then(() => { out.first = log.splice(0); return loadPhoneLink(); }).then(() => { out.again = log.splice(0); });""") if "wizPhoneReady" in (STATIC / "js" / "wizard.js").read_text(encoding="utf-8") else {}
if got is not None:
    ok("the setup counts as done before the address is shown", got.get("first") == ["api/phone?home=true", "api/setup/done", "drawn with address"], got)
    ok("only once", got.get("again") == ["api/phone?home=true", "drawn with address"], got)

# Safari drops the page while the app from the home screen is open: loaded again, the setup goes on at its step, and the tour still follows
got = js("wizfirst", """var kept = {}, sessionStorage = { getItem: (k) => kept[k] ?? null, setItem: (k, v) => { kept[k] = v; }, removeItem: (k) => { delete kept[k]; } };
  var done = false, wiz = {}, WIZ = Array(11).fill({}), SET = () => ({ setup_done: done }), hostKind = () => "mac", $ = () => ({}), document = { body: { classList: { add() {} } } }, drawWizard = () => {};
""" + part("js/wizard.js", "function wizKeep", "// the new step comes in") + part("js/wizard.js", "function openWizard", "function closeWizard") + """
  openWizard(); out.first = [wiz.tour, wiz.again]; wizKeep(9); done = true; openWizard(9); out.resumed = [wiz.tour, wiz.again]; wizKeep(null); openWizard(); out.later = [wiz.tour, wiz.again]; openWizard(4); out.reloaded = [wiz.tour, wiz.again];""")
if got is not None:
    ok("the first setup ends with the tour, loaded again in between or not", got.get("first") == [True, False] and got.get("resumed") == [True, True], got)
    ok("the setup once more: no tour", got.get("later") == [False, True] and got.get("reloaded") == [False, True], got)

# iOS 27 has "Share" in a menu beside the address, "Add to Home Screen" behind an arrow: the steps say where
tour = (STATIC / "js" / "tour.js").read_text(encoding="utf-8")
ok("the way to the home screen fits a newer iPhone", "in the menu next to the address" in tour and "tap the arrow" in tour)

# the first sticker of all, nothing in the storage yet: "All spools in storage already have a tag" sent a new user looking for them
got = js("firststicker", """var n = 0, L = (x) => x, esc = String, highlight = () => {}, $ = () => null, allSpools = () => Array(n).fill({}), el = { querySelectorAll: () => [] }, p = { tag: { uid: "04" }, unlinked: [] };
""" + part("js/spool.js", "function renderPlain", "function renderUnmapped") + """
  renderPlain(el, p); out.none = el.innerHTML; n = 2; renderPlain(el, p); out.two = el.innerHTML;""")
if got is not None:
    ok("empty storage: how to create the spool, not that all have a tag", "already have a tag" not in got.get("none", "already have a tag") and "Spool missing?" in got["none"], got)
    ok("with spools it is said as before", "already have a tag" in got.get("two", ""), got)

# the second spool of a color with a storage as the setup makes it (no reserve): the message sent to the storage settings, but only "OK" was there
src = (STATIC / "js" / "spool.js").read_text(encoding="utf-8")
got = js("noplace", """var log = [], answer = true, tr = (x) => x, L = tr, ask = (m, o) => { log.push(o.ok || "OK"); return Promise.resolve(answer); }, openOpt = (x) => log.push(x);
""" + part("js/spool.js", "async function noPlace", "// retrofitted") + """
  noPlace("There is no reserve yet. You can add one in the storage settings.", "x").then(() => { out.go = log.splice(0); answer = false; return noPlace("In the storage settings you can", "x"); })
    .then(() => { out.no = log.splice(0); answer = true; return noPlace("Database busy", "x"); }).then(() => { out.other = log.splice(0); });""") if "function noPlace" in src else {}
if got is not None:
    ok("the button leads to the storage settings", got.get("go") == ["Set up storage", "layouttool"], got)
    ok("cancelled, or another message: it stays here", got.get("no") == ["Set up storage"] and got.get("other") == ["OK"], got)
ok("scanned and added by hand", "noPlace(r.msg" in src and "noPlace(e.raw || e.message" in (STATIC / "js" / "manual.js").read_text(encoding="utf-8"))
done()
