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
let overview, panel, pick, deliv, batch, audit;
const sessionStorage = { getItem: (k) => store[k] ?? null, setItem: (k, v) => { store[k] = v; }, removeItem: (k) => { delete store[k]; } };
const document = { activeElement: null, body: { classList: { contains: () => false } } };
const busyForAsk = () => busy, cabOpenEdits = () => false, langReload = () => { loads++; }, clearTimeout = () => {}, setTimeout = () => { waits++; };
""" + re.search(r"^function followLang.*?^}", nav, re.S | re.M)[0] + """
const see = (version, lang = "en") => { overview = { version, settings: { lang } }; followLang(); out.push([loads, waits]); };
see("1.0.0"); see(undefined);          // the same one, a server that does not say
busy = true; see("1.1.0"); busy = false;
see("1.1.0");                          // loads anew
see("1.1.0"); see("1.1.0");            // still the old page (a proxy kept it): not again and again
return JSON.stringify(out); })()"""
run = [shutil.which("node"), "-p"] if shutil.which("node") else ["/usr/bin/osascript", "-l", "JavaScript", "-e"] if sys.platform == "darwin" else None
if run:
    r = subprocess.run([*run, code], capture_output=True, text=True, timeout=60)
    ok("loaded anew once, after what somebody is doing", re.sub(r"\s", "", r.stdout) == "[[0,0],[0,0],[0,1],[1,1],[1,1],[1,1]]", r.stdout + r.stderr[-300:])
done()
