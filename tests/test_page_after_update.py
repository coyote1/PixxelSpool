"""PixxelSpool was updated while pages were open on other devices (a tablet on the wall, the app on the home screen): they load the
new interface by themselves, once, and not while somebody is in the middle of something. The old one would go on against the new
server for days."""
import json
import re
import shutil
import subprocess
import sys

from helper import ROOT, Client, begin, done, ok
from filament_tool import __version__, main

begin()
c = Client(main.app)
page = c.request("GET", "/").text
ok("the page knows its version", f"window.PS_RELEASE={json.dumps(__version__)};" in page)
ok("the server says which one runs", c.request("GET", "/api/overview").json()["version"] == __version__)

nav = (ROOT / "filament_tool" / "static" / "js" / "nav.js").read_text(encoding="utf-8")
code = """(() => { let loads = 0, store = {}, busy = false, waits = 0, out = [];
const LANG = "en", LANG_NAMES = [["en"], ["de"]], window = { PS_RELEASE: "1.0.0" }, SORT = {}, wiz = {};
let overview, panel, pick, deliv, batch, audit, TIDY = null, TIDY_OPEN = false, queueUps = [], tmfCtl = null, tmf = null, imgEl = null, view = "print", fields = [], shown = "", strip = { phone: () => true };
const sessionStorage = { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; }, removeItem: (k) => { delete store[k]; } };
const addEventListener = (ev, f) => { document.typed = (target) => f({ isTrusted: true, target }); };
const document = { activeElement: null, querySelector: () => shown || null, querySelectorAll: () => fields, body: { classList: { contains: () => false } } };
const busyForAsk = () => busy, cabOpenEdits = () => false, langReload = () => { loads++; }, clearTimeout = () => {}, setTimeout = () => { waits++; };
""" + re.search(r"^const typedIn.*?^function followLang.*?^}", nav, re.S | re.M)[0] + """
const see = (version, lang = "en") => { overview = { version, settings: { lang } }; followLang(); out.push([loads, waits]); };
see("1.0.0"); see(undefined);          // the same one, a server that does not say
busy = true; see("1.1.0"); busy = false;
see("1.1.0");                          // loads anew
see("1.1.0"); see("1.1.0");            // still the old page (a proxy kept it): not again and again
// in the middle of something: each of them alone keeps the page, and it follows once it is over
store = {}; followLang.off = false; loads = waits = 0; out = [out, []];
const keeps = (on, off) => { on(); overview = { version: "1.2.0", settings: { lang: "en" } }; const w = waits; followLang(); out[1].push(loads === 0 && waits === w + 1); off(); };
keeps(() => { TIDY = {}; TIDY_OPEN = true; }, () => { TIDY_OPEN = false; });        // tidying up (one put aside does not count)
keeps(() => { queueUps = [{}]; }, () => { queueUps = []; });                          // a print file on its way, or one to send again
keeps(() => { tmfCtl = {}; }, () => { tmfCtl = null; });                             // a 3MF file being checked
keeps(() => { tmf = {}; }, () => { tmf = null; });                                    // its result
keeps(() => { imgEl = {}; }, () => { imgEl = null; });                                // a picture to pick colors from
keeps(() => { strip.want = "p1"; }, () => { strip.want = null; });                     // the card of a printer over the page of a phone
keeps(() => { shown = "menu"; }, () => { shown = ""; });
const field = { value: "http://ha", matches: () => true, getClientRects: () => [1] };
fields = [field]; keeps(() => document.typed(field), () => { fields = []; });          // typed, then left for another app
followLang(); out[1].push(loads === 1);
return JSON.stringify(out); })()"""
run = [shutil.which("node"), "-p"] if shutil.which("node") else ["/usr/bin/osascript", "-l", "JavaScript", "-e"] if sys.platform == "darwin" else None
if run:
    r = subprocess.run([*run, code], capture_output=True, text=True, timeout=60)
    ok("loaded anew once, after what somebody is doing: tidying up, sending a file, checking one, typing", re.sub(r"\s", "", r.stdout) == "[[[0,0],[0,0],[0,1],[1,1],[1,1],[1,1]],[" + ",".join(["true"] * 9) + "]]", r.stdout + r.stderr[-300:])
done()
