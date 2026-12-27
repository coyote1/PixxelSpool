"""The window "NFC sticker" waits for a sticker, and something else lies on the reader: it stays what it is, run with its own functions
(node, or what macOS brings along)."""
import json
import shutil
import subprocess
import sys
from helper import DATA, ROOT, Client, begin, done, ok

begin()
from filament_tool import stickers
from filament_tool.main import app

# at home, over http, browsers do not say that a request comes from the page itself: without a type it would be blocked (access.same_origin_only)
stickers.expect("spool", 7, "http://pixxelspool.local/#spool=7")
Client(app).post("/api/linktag/cancel", json={}, headers={"Origin": "http://pixxelspool.local", "User-Agent": "Mozilla/5.0"})
ok("the page that is left can end the waiting over http, too", not stickers.waiting())
JS = ROOT / "filament_tool" / "static" / "js"
src = (JS / "stickers.js").read_text(encoding="utf-8")
CODE = """
var Blob, addEventListener, removeEventListener, navigator, ordSheet, out = {}, said = [], asked = [], answer = true, calls = [], closed = 0, slow = null;
var L = (t, ...a) => t.replace(/\\{(\\d)\\}/g, (m, i) => a[i]), tr = (t) => t, T = (t) => t, esc = (t) => t, cname = (p) => p.name, COLON = ": ", panel = null;
var toast = (t) => said.push(t), showSpool = () => {}, refresh = async () => {}, allSpools = () => [], setTimeout = () => 0, clearTimeout = () => {};
var askConfirm = async (t, o) => { asked.push(o.title + "|" + t); return answer; };
var api = async (path, o) => { calls.push((o?.method || "GET") + JSON.stringify(o?.body ?? "")); if (!o && slow) await slow(); return o ? { seconds: 90 } : { stickers: [], bambu: false }; };
%s
drawStickers = () => {};
var rest = async () => { for (let i = 0; i < 40; i++) await null; };
var win = (what, wait, has = []) => { said = []; asked = []; calls = []; closed = 0; slow = null;
  return stickSheet = { what, id: 7, p: { id: 7, line: "PLA", name: "Red" }, wait, data: { stickers: has.map((uid) => ({ uid })), bambu: false }, sh: { close: () => closed++ } }; };
var other = { id: 9, line: "PETG", name: "Blue" }, plain = { kind: "plain", uid: "04AA", tag: { uid: "04AA" } };
(async () => {
  let c = win("spool", true);
  out.bambu = [{ kind: "known", tag: {}, spool: other }, { kind: "new", tag: {}, product: other }, { kind: "unmapped", tag: { detailed_type: "ABS" } }].map((r) => stickScanned(r));
  out.bambu_after = [closed, c.wait, said];
  c = win("spool", true); stickScanned({ kind: "sample", uid: "04AA", product: other, msg: "taken" }); await rest(); out.sample = [asked, calls[0], c.wait, closed];
  c = win("color", true); stickScanned({ kind: "known", uid: "04AA", spool: other, msg: "taken" }); await rest(); out.color = [asked, calls[0], c.wait, closed];
  c = win("spool", false); stickScanned(plain); await rest(); out.early = [asked, calls[0], c.wait, closed];
  answer = false; c = win("spool", false, ["04BB"]); stickScanned(plain); await rest(); out.no = [asked, calls.length, c.wait, closed]; answer = true;
  c = win("spool", false); out.look = [stickScanned({ kind: "known", tag: {}, spool: other }), closed];
  // written while the page still asks for the list
  c = win("spool", true); slow = async () => { slow = null; await stickNote(c, "written"); }; stickScanned(plain); await rest(); out.written = [c.wait, c.note];
  // the page is left while it waits: the server waits for no sticker any more
  stickSheet = null; let shut; const hooks = {}, sent = [];
  addEventListener = (n, f) => { hooks[n] = f; }; removeEventListener = (n, f) => { if (hooks[n] === f) delete hooks[n]; }; navigator = { sendBeacon: (u, b) => sent.push(u + " " + b?.type) }; Blob = function (x, o) { this.type = o.type; };
  ordSheet = () => { const p = new Promise((r) => { shut = r; }); p.wrap = { addEventListener() {} }; return p; };
  await openStickers("spool", 7, {}); hooks.pagehide?.(); out.left = [sent.length]; stickSheet.wait = true; hooks.pagehide?.(); out.left.push(sent.join()); shut(); await rest(); out.left.push(Object.keys(hooks).length, sent.length);
  out.end = true;
})();
""" % src
node = shutil.which("node")
if node:
    run, text = [node], CODE + "\nsetImmediate(() => console.log(JSON.stringify(out)));"
elif sys.platform == "darwin":
    run = ["/usr/bin/osascript", "-l", "JavaScript"]
    text = f"""ObjC.import("JavaScriptCore"); const c = $.JSContext.alloc.init; c.evaluateScript({json.dumps(CODE)});
JSON.stringify(ObjC.deepUnwrap(c.evaluateScript("out").toDictionary))"""
else:
    run = None
if run:
    file = f"{DATA}/window.js"
    open(file, "w", encoding="utf-8").write(text)
    p = subprocess.run([*run, file], capture_output=True, text=True, timeout=60)
    r = json.loads(p.stdout or "{}")
    ok("the script ran to its end", r.get("end"), r or p.stderr)
    ok("a Bambu spool is not the sticker: the window goes on waiting and says which one it was", r.get("bambu") == [True] * 3 and r.get("bambu_after")
       == [0, True, ["PETG Blue #9", "Blue was not stored. Scan the spool again.", "ABS was not stored. Scan the spool again."]], (r.get("bambu"), r.get("bambu_after")))
    take = 'POST{"take":"04AA"}'
    ok("one on a color sample: asked", r.get("sample") == [["PLA Red #7|This sticker already belongs to Color sample: PETG Blue. Use it here from now on?"], take, True, 0], r.get("sample"))
    ok("one on a spool, for a color", r.get("color") == [["Color sample: PLA Red|This sticker already belongs to PETG Blue #9. Use it here from now on?"], take, True, 0], r.get("color"))
    ok("placed before the button was pressed: for this spool", r.get("early") == [["New sticker tag|PLA Red #7"], take, True, 0], r.get("early"))
    ok("no: nothing happens, the window stays", r.get("no") == [["PLA Red #7|This is another sticker. Use it here from now on? The one used so far is unlinked."], 0, False, 0], r.get("no"))
    ok("not waiting: another spool opens as ever", r.get("look") == [False, 1], r.get("look"))
    ok("written before the list came: said, not waiting on", r.get("written") == [False, "written"], r.get("written"))
    ok("left or loaded again while it waits: the next sticker is not for it any more", r.get("left") == [0, "api/linktag/cancel application/json", 0, 1], r.get("left"))
done()
