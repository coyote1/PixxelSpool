"""Small rules of the pages, run with their own functions (node, or what macOS brings along): the humidity limit of a material (the
server has the same rule), the shopping list as text, when a warning makes a sound, two scans while the server is slow, the picture of
the control window, two sensors chosen while the first is still being saved,
a failed upload."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

from filament_tool.watcher import ams_hum_limit

begin()
JS = ROOT / "filament_tool" / "static" / "js"
# what the printers and the catalog call their materials, and the highest good humidity for each
LIMITS = {20: ["PA", "PA-CF", "PA-GF", "PA-S", "PA6-CF", "PA6-GF", "PA12-CF", "PAHT-CF", "PPA-CF", "PPA-GF", "PC", "PC FR", "PC-ABS", "TPU", "TPU-AMS", "TPU 95A HF", "PVA"],
          30: ["PETG", "PETG-CF", "PETG HF", "PCTG", "PCTG-CF", "PET-CF", "PET", "ABS", "ABS-GF", "ASA", "ASA-CF", "ASA Aero", "HIPS"],
          50: ["PLA", "PLA-CF", "PLA Basic", "PLA Pastel", "PLA Tough+", "PHA", "PP", ""]}


def function(file, name):
    m = re.search(rf"^(?:async )?function {name}\([^\n]*(?:\}}$|\n.*?^\}})", (JS / file).read_text(encoding="utf-8"), re.M | re.S)
    return m.group(0) if m else ""


ams = (JS / "ams.js").read_text(encoding="utf-8")
play = ams[ams.index("  let ac = null, open = true;"):ams.index("  img.onload = () => img.parentElement")]
CODE = """
var out = {}, told = 0, box = "", waits = [];
var L = (t) => t, Lp = (n) => n + " spools", tr = (t) => t, T = (t) => t, esc = (t) => t, cname = (p) => p.name, dateShort = () => "", todayIso = () => "", navigator = {};
var SET = () => ({}), isEmptyTray = () => false, toast = () => {}, alertBeep = () => told++, CABS = () => [{ key: "a" }, { key: "b" }];
var insights, overview, winFrame = (c, html) => { box = html; throw 0; };
var TIDY, slotOf = () => null, tidyThere = () => true, tidyMv = () => ({}), tidySave = () => {}, tidyFinished = () => {}, api = () => new Promise((yes) => waits.push(yes));
var queueUps = [{ step: "wait" }], queueUpRuns = false, drawUps = () => {}, loadArchive = () => {}, demoOver = () => {}, qupSend = (u) => { u.stop = () => {}; return Promise.reject(new Error("no")); };
var lastClimWarn = %(first)s, vpData = { on: false }, document;
%(functions)s
var rest = async () => { for (let i = 0; i < 20; i++) await null; };
(async () => {
  out.limits = %(materials)s.map((type) => amsHumLimit([{ type }]));
  const p = { id: 1, line: "PLA Basic", name: "Red" }, q = { id: 2, line: "PLA Basic", name: "Blue" };
  insights = { shopping: { noted: [{ ...p, qty: 1, state: "" }, { ...q, qty: 4, state: "ordered" }], below_min: [{ ...p, need: 2 }, { ...q, need: 1 }] } };
  try { shareList(); } catch (e) { if (e) throw e; }
  out.share = box.match(/\\d+(?=× )/g).join() + " " + box.match(/\\d+(?= spools)/)[0];
  const warn = (a, b) => { told = 0; overview = { ha: { climate: { a: { hum: a, max_hum: 50 }, b: { hum: b, max_hum: 50 } } } }; drawClimWarn(); return told; };
  out.beeps = [warn(60, 60), warn(60, 40), warn(60, 60), warn(40, 40), warn(40, 60)].join();
  TIDY = { fin: [{ id: 1, to: "x" }, { id: 2, to: "y" }], placed: [], focus: 1 };
  const two = [tidyPut(1, true), tidyPut(1, true)]; waits.forEach((yes) => yes({})); await Promise.all(two); out.placed = TIDY.placed.join();
  waits = []; const late = tidyPut(2); TIDY = null; waits[0]({}); await late; out.ended = "quiet";
  // two sensors of the room, the second one chosen before the first is saved
  var stored = {}, saves = [], saveSettings = (patch) => new Promise((yes) => saves.push(() => { for (const [k, v] of Object.entries(patch.into || {})) stored[k] = { ...stored[k], ...v }; Object.assign(stored, { ...patch, into: undefined }); yes(true); }));
  SET = () => stored;
  {
%(into)s
    const both = [saveInto("room", "temp", "sensor.a"), saveInto("room", "hum", "sensor.b")];
    for (let i = 0; i < 2; i++) { await rest(); saves[i]?.(); } await Promise.all(both); out.sensors = JSON.stringify(stored.room);
  }
  // two sounds of the clock turned off quickly, one after the other
  {
    let cfg = { mute: [] }; const wait = [], save = (patch) => new Promise((yes) => wait.push(() => { cfg = { ...cfg, ...patch }; yes(true); })), sound = (snd) => ({ dataset: { snd }, classList: { toggle() {} }, setAttribute() {} });
%(mute)s
    const both = [mute(sound("scan")), mute(sound("back"))];
    for (let i = 0; i < 2; i++) { await rest(); wait[i]?.(); } await Promise.all(both); out.muted = cfg.mute.join();
  }
  // the virtual printer could not be switched on: both of its switches go back
  {
    const sw = [{ checked: true }, { checked: true }]; document = { querySelectorAll: () => sw };
    api = () => Promise.reject(new Error("no")); await saveVp({ on: true }); out.vprinter = sw.map((s) => s.checked).join();
  }
  // an upload that failed: nothing is on its way any more, so that its x takes the row away instead of stopping it
  await qupRun(); out.failed = queueUps[0].step + " " + queueUps[0].stop;
  // the picture is replaced: the old stream ends and must not start it once more
  var starts = 0, again = 0, CAMREAD = true, img = { onerror: () => again++ }, ends = [];
  var AbortController = function () { const s = { aborted: false }; this.signal = s; this.abort = () => { s.aborted = true; }; };
  var camRead = () => { starts++; return new Promise((yes) => ends.push(yes)); };
  {
%(play)s
    play(); play(); ends[0](); await rest(); out.replaced = `${starts} ${again}`;
    ends[1](); await rest(); out.broken = `${starts} ${again}`;
  }
})().catch((e) => (out.error = String(e)));
"""
mute = re.search(r"^  let muting = .*?^  \}\)\);$", (JS / "clock.js").read_text(encoding="utf-8"), re.M | re.S)
every = [m for ms in LIMITS.values() for m in ms]
climate = (JS / "climate.js").read_text(encoding="utf-8")
into = re.search(r"^let intoTurn = .*?\)\)\);$", (JS / "looks.js").read_text(encoding="utf-8"), re.M | re.S)
code = CODE % {"into": into.group(0) if into else "const saveInto = (key, id, value) => saveSettings({ [key]: { ...SET()[key], [id]: value } });",
               "mute": mute.group(0) if mute else "const mute = (s) => save({ mute: [...cfg.mute, s.dataset.snd] });", "first": re.search(r"let lastClimWarn = (.*?);", climate).group(1), "materials": json.dumps(every), "play": play.replace("encodeURIComponent(p.id)", "1"),
               "functions": "\n".join(function(*f) for f in (("ams.js", "amsHumLimit"), ("orders.js", "shareList"), ("climate.js", "drawClimWarn"), ("tidy.js", "tidyPut"), ("queueup.js", "qupRun"), ("printersettings.js", "saveVp")))}
want = [n for n, ms in LIMITS.items() for _ in ms]
got = [ams_hum_limit([{"type": m}]) for m in every]
ok("the server's limit of every material", got == want, [(m, g, w) for m, g, w in zip(every, got, want) if g != w])
ok("the name of a color changes nothing", ams_hum_limit([{"type": "PLA", "sub": "PLA Pastel"}]) == 50)
ok("the most delicate one counts", ams_hum_limit([{"type": "PLA"}, {"type": "PCTG"}, {"type": "PA6-CF"}]) == 20)
node = shutil.which("node")
if node:
    run, text = [node], code + "\nsetTimeout(() => console.log(JSON.stringify(out)), 50);"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/rules.js"
    open(file, "w", encoding="utf-8").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", "broken" in got, got or r.stderr)
    ok("the page has the same limits", got.get("limits") == want, [(m, g, w) for m, g, w in zip(every, got.get("limits") or [], want) if g != w])
    for name, key, value in (("shared list: what is missing comes on top of what is noted, an ordered color has its own line", "share", "3,1 4"),
                             ("a sound for a storage that became too humid, not when one is fine again", "beeps", "1,0,1,0,1"),
                             ("two scans while the server is slow: put away once", "placed", "1"), ("tidying ended meanwhile", "ended", "quiet"),
                             ("a replaced picture does not start itself again", "replaced", "2 0"), ("a broken one does", "broken", "2 1"),
                             ("a failed upload can be removed", "failed", "fail null"),
                             ("two sounds of the clock turned off quickly: both are saved", "muted", "scan,back"),
                             ("the virtual printer was not switched on: its switches go back", "vprinter", "false,false"),
                             ("two sensors chosen quickly: both are saved", "sensors", '{"temp":"sensor.a","hum":"sensor.b"}')):
        ok(name, got.get(key) == value, got or r.stderr)

# an answer that did not come
settings, live, orders = ((JS / f).read_text(encoding="utf-8") for f in ("printersettings.js", "live.js", "orders.js"))
arc = settings[settings.index('$("#arcgb").onchange'):]
ok("a smaller archive only when it is known what goes", re.search(r"archive\?fit=.*?catch \(e\) \{ toast\(.*?return; \}", arc[:900]) is not None)
views = {v for f in JS.glob("*.js") for v in re.findall(r'showView\("(\w+)"', f.read_text(encoding="utf-8"))}
ok("a new day: the pages it loads again exist", set(re.findall(r'view === "(\w+)"', live[live.index("function dayPages"):].split("\n")[0])) <= views | {"statsview"}
   and 'view === "statsview"' in live, views)
css = (JS.parent / "css" / "stripcard.css").read_text(encoding="utf-8")
hides = re.findall(r"(body\.cardup[^{}]*) \.delivbar \{ opacity: 0", css)
ok("phone, a delivery is scanned: the bar with the store buttons stays visible, as the card is hidden then",
   ".delivwait) :is(#stripcard" in css and hides and all(":not(.delivwait)" in h for h in hides), hides)
ok("a status that was not saved does not stay", re.search(r"if \(!await entry\(\+sel\.dataset\.state.*?sel\.value = ", orders) is not None)
frame = (JS / "dialogs.js").read_text(encoding="utf-8")
frame = frame[frame.index("function winFrame("):]
early = re.search(r'addEventListener\("click", \(e\) => \{ if \(wrap\._gone \|\| e\.detail && performance\.now\(\) - w\.at < (\d+)\) \{ e\.preventDefault\(\); e\.stopImmediatePropagation\(\)', frame)
ok("a double tap on Empty does not answer the question it opens, unread", early is not None and 250 <= int(early[1]) <= 500, early)

# 701 to 1400 px: the open search field lies over the tabs. Left with the hits still open (Tab, a click into the page, the keyboard of a
# tablet put away) it stayed there but became see-through: the tabs showed in it and did not react
top = (JS.parent / "css" / "topbar.css").read_text(encoding="utf-8")
wide = re.findall(r"header \.search:is\(([^{]*)\) \{\s*--sw: var\(--grp", top)
solid = re.findall(r"header \.search(?::is\((.*)\)|(:focus-within)) input \{ background-color: var\(--card\); \}", top)
ok("the search field is solid for as long as it lies over the tabs", len(wide) == 1 and [x or y for x, y in solid] == wide, (wide, solid))
done()
