"""The first touch unlocks the sounds on the iPhone, and nobody may hear one of them for it. Runs the end of js/sound.js with a player
that behaves like Safari: refuses before a touch, answers later, and does not say so in the order of the calls (node, or macOS)."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
src = (ROOT / "filament_tool" / "static" / "js" / "sound.js").read_text()
part = src[src.index("const sounds = {}"):]
CODE = """
var out = {}, heard = [], waiting = [], touched = false, on = {}, SOUNDS = { ok: 1, err: 1, weigh: 1 };
var makeSound = () => 0, pref = () => "on", navigator = {}, setTimeout = () => {}, Blob = function () {}, made = 0;
var window = { requestIdleCallback: () => {} }, URL = { createObjectURL: () => "blob:" + ++made };
var document = { addEventListener: (e, f) => (on[e] = f) };
function Audio(src) { this.src = src; this.muted = false; this.free = false; }
Audio.prototype.setAttribute = Audio.prototype.pause = () => {};
Audio.prototype.play = function () {
  if (touched) this.free = true;
  if (!this.free) return new Promise((yes, no) => waiting.push(() => no({ name: "NotAllowedError" })));
  heard.push(this.src.startsWith("blob:") ? "sound" : "silence");
  return new Promise((yes) => waiting.push(yes));
};
%s
var rest = async () => { for (let i = 0; i < 30; i++) await null; }, answer = async () => { const w = waiting; waiting = []; for (const f of w) f(); await rest(); };
(async () => {
  beep("ok").catch(() => {}); await answer(); out.before = heard.join();
  on.pointerdown(); await answer(); out.refused = heard.join();
  on.pointerdown(); touched = true; on.touchend(); await answer(); on.click(); await answer(); touched = false; on.click(); await answer();
  out.touch = [...new Set(heard)].join(); heard = [];
  touched = true; on.click(); await answer(); touched = false; heard = [];
  beep("err"); beep("ok"); beep("weigh"); await answer(); out.after = heard.join();
  heard = []; touched = true; on.pointerdown(); on.click(); await answer(); out.later = heard.join();
  out.end = "yes";
})().catch((e) => (out.error = String(e)));
"""
code, node = CODE % part, shutil.which("node")
if node:
    run, text = [node], "const later = globalThis.setTimeout; {" + code + "\nlater(() => console.log(JSON.stringify(out)), 50); }"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(code)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/touch.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("the script ran to its end", got.get("end") == "yes", got or r.stderr)
    for name, key, want in (("before any touch nothing plays", "before", ""), ("a refused touch: still nothing", "refused", ""),
                            ("the touch that is allowed plays silence only", "touch", "silence"), ("then the sounds work, without another touch", "after", "sound,sound,sound"),
                            ("later touches play nothing", "later", "")):
        ok(name, got.get(key) == want, got or r.stderr)
done()
