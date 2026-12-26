"""The window that starts a print, a spool is assigned there: one of another material does not stand for the filament of the file, nothing
is waited for once the printer is busy, and what was said about it goes when the filament has a slot. After a start that failed the button
only works when all is chosen and the build plate is said to be empty. Runs rpAssign and ready of js/printagain.js (node, or macOS)."""
import json
import re
import shutil
import subprocess
import sys
from helper import DATA, ROOT, begin, done, ok

begin()
src = (ROOT / "filament_tool" / "static" / "js" / "printagain.js").read_text()
cut = lambda a, b, of=src: of[of.index(a):of.index(b)]        # noqa: E731
ask = (ROOT / "filament_tool" / "static" / "js" / "dialogs.js").read_text()
failed = re.search(r"failed: (\(\) => \{.*?\}) \}\);", src)
CODE = """
var out = {}, L = (t, ...a) => t.replace("{0}", a[0]), document = {}, overview, looks, print, said, plan, st, pre, closed = false, traySpool, onAms, amsNew, setTimeout = (f) => f();
var fe = { id: 1, type: "PLA", color: "#00AE42" }, okBtn = { classList: { add() {}, remove() {} } }, w = {}, okv = () => true, o = {}, dlg = {}, body = { querySelector: () => null }, spool;
var pl = () => ({ filaments: [fe] }), prn = () => plan.printers.find((x) => !x.why), say = (t) => { said = t; }, rpSoft = (f) => f(), dist = (a, b) => (a === b ? 0 : 50), lineMat = (l) => l;
var assignTray = async (t, o) => { o.sort([]); await o.done(spool); };
%s
var start = (mat, does) => {
  spool = { id: 9, product_id: 77, line: mat, hex: "#111111" }; said = ""; looks = 0; pre = {}; overview = { ams: [{ entity: "bambu:0", printer: "p2", name: "S1" }] };
  st = { printer: "p2", slots: { 1: "" }, manual: new Set(), empty: true }; plan = { printers: [{ id: "p2", why: "", slots: [] }] }; traySpool = () => spool;
  onAms = async () => { looks++; does(plan.printers[0]); }; amsNew = () => { st.slots = { 1: pre.prefer && plan.printers[0].slots.length ? 0 : "" }; ready(); };
  return rpAssign({ dataset: { rpassign: "bambu:0", fe: "1" } });
};
var slot = (type) => ({ name: "S1", type, product_id: 77, color: "#111111" });
(async () => {
  await start("PETG", (p) => { p.slots = [slot("PETG")]; }); out.other = [!pre.prefer, said, looks];
  st.slots = { 1: 4 }; ready(); out.chosen = said;
  await start("PLA", (p) => { p.why = "Not while the printer is printing"; }); out.busy = [said, looks];
  await start("PLA", (p) => { if (looks > 2) p.slots = [slot("PLA")]; }); out.fits = [pre.prefer[1], said, looks, okBtn.disabled];
  await start("PLA", () => {}); out.never = said;
  st.slots = { 1: 0 }; ready(); looks = 0; o = { before: async () => { st.empty = false; return false; }, failed: %s };
  await submit(); out.failed = [okBtn.disabled, looks];
})().catch((e) => { out.error = String(e); });
""" % (cut("    const submit = async", "    wrap.onclick", ask) + cut("  const ready = ()", "  const slotOf = ") + cut("  const slotOf = ", "  // ARC-2:") + cut("  const sameType = ", "  // a line of another brand") + cut("  const wrongMat = ", "  const slotOpts = ")
       + cut("  const rpAssign = ", "  body.onclick = async"), failed.group(1) if failed else "null")
node = shutil.which("node")
if node:
    run, text = [node], "{ const later = globalThis.setTimeout;" + CODE.replace(", setTimeout = (f) => f()", "").replace("setTimeout(r, 400)", "later(r, 0)") + "\nlater(() => console.log(JSON.stringify(out)), 1500); }"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/assign.js"
    open(file, "w").write(text)
    r = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    got = json.loads(r.stdout or "{}")
    ok("another material: not taken for the filament of the file, said at once", got.get("other") == [True, "The spool is assigned, but this print needs PLA.", 1], got or r.stderr)
    ok("another slot was chosen: that is over", got.get("chosen") == "", got)
    ok("the printer prints: nothing to wait for, nothing to say", got.get("busy") == ["", 1], got)
    ok("it fits: its slot is chosen once the printer names it", got.get("fits") == [77, "", 3, False], got)
    ok("the printer never names it", "not taken over" in str(got.get("never")), got)
    ok("the start failed, the build plate is not said to be empty any more: locked, and looked at anew", got.get("failed") == [True, 1], got)
done()
