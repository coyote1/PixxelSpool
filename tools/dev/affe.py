#!/usr/bin/env python3
"""A random user: clicks, types, swipes and goes back through the whole interface, while the server scans, prints, restarts
and a second device changes things. After every step it checks that the page is still all right. Not part of the tests.

    pip install playwright && playwright install chromium     # once, in the Python environment PixxelSpool runs in
    python3 tools/dev/affe.py --seed 1 --runs 5 --cut         # five runs of a minute at most, numbers 1 to 5
    python3 tools/dev/affe.py --replay <found>.json           # play a find again, --show: watch it

The same number chooses the same way (timing can still differ), and also phone or computer, light or dark, German or English,
advanced control on or off, storage full or empty, server quick or slow; --phone/--pc, --lang, --theme, --adv, --empty and
--slow decide that by hand. --cut shortens every new find to the fewest steps that still lead to it. A find is a hint, not yet
a mistake: "two" (a window over another one after an event) and "reload" in particular need a look.
It starts a server of its own on 127.0.0.1 with a throw-away data folder and simulated printers; neither the server nor the
browser reaches anything outside this computer. --data DIR starts from a copy of that folder instead of the built-in one
(never one with real printers or Home Assistant).

--start leads to a part a random user hardly reaches: wizard (the first setup), files (every file choice gets right, wrong,
empty and huge files), labels (the page for labels), password (with an app password, and the sign-in ends in the middle),
devices (a reader, a scale and a pixel clock that scan, weigh, sleep and vanish).
"""
import argparse
import json
import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


# ============================================================ the server (a process of its own: affe.py --serve port data)
def shut_network() -> None:
    """Only this computer can be reached, and no other program is started."""
    import errno
    import socket

    def local(host) -> bool:
        return str(host or "localhost") in ("localhost", "::1") or str(host).startswith("127.")
    real, names = {n: getattr(socket.socket, n) for n in ("connect", "connect_ex", "sendto")}, socket.getaddrinfo

    def only(name):
        def call(sock, *a):
            to = a[-1]
            if sock.family in (socket.AF_INET, socket.AF_INET6) and not local(to[0]):
                raise OSError(errno.ENETUNREACH, "no network in this test")
            return real[name](sock, *a)
        return call

    def only_names(host, *a, **k):
        if not local(host):
            raise socket.gaierror(socket.EAI_NONAME, "no network in this test")
        return names(host, *a, **k)
    for n in real:
        setattr(socket.socket, n, only(n))
    socket.getaddrinfo = only_names

    class NoProgram(subprocess.Popen):
        def __init__(self, *a, **k):
            raise OSError("no other programs in this test")
    subprocess.Popen = NoProgram
    subprocess.run = lambda args, *a, **k: subprocess.CompletedProcess(args, 1, "", "no other programs in this test")


def fill() -> None:
    """The built-in storage: 40 spools of many colors in a cabinet and a reserve, some opened, one empty."""
    from filament_tool import db
    with db.session(write=True) as c:
        slots = [r[0] for r in c.execute("SELECT id FROM slots ORDER BY id")]
        prods = [r[0] for r in c.execute("SELECT id FROM products WHERE variant_id IS NOT NULL ORDER BY id")][::7][:40]
        cols = {r[1] for r in c.execute("PRAGMA table_info(spools)")}
        for n, p in enumerate(prods):
            i = c.execute("INSERT INTO spools (product_id,status,weight_g) VALUES (?,?,1000)", (p, "empty" if n == 39 else "stored")).lastrowid
            c.execute("UPDATE spools SET tray_uid=? WHERE id=?", (f"{0xAF0000 + n:032X}", i))
            if n < len(slots) and n < 34 and "slot_id" in cols:
                c.execute("UPDATE spools SET slot_id=? WHERE id=?", (slots[n], i))
            if n % 3 == 0:
                c.execute("UPDATE spools SET remain_pct=?, opened_at=datetime('now','-20 days') WHERE id=?", (90 - n * 2, i))


def report(name: str, state: str, pct: int, color: str) -> dict:
    tray = [{"id": str(i), "tray_type": "PLA", "tray_color": x, "tray_info_idx": "GFA00", "tray_uuid": "0" * 32, "tag_uid": "0" * 16,
             "remain": 60, "tray_weight": "1000", "nozzle_temp_min": "190", "nozzle_temp_max": "230"} for i, x in enumerate((color, "00AE42FF", "FFFFFFFF"))]
    return {"print": {"gcode_state": state, "subtask_name": name, "task_id": "500", "subtask_id": "500", "mc_percent": pct, "mc_remaining_time": 60,
                      "layer_num": pct, "total_layer_num": 100, "bed_temper": 60, "bed_target_temper": 60, "nozzle_temper": 220, "nozzle_target_temper": 220,
                      "nozzle_diameter": "0.4", "nozzle_type": "stainless_steel", "spd_lvl": 2, "hms": [], "s_obj": [], "wifi_signal": "-48dBm",
                      "lights_report": [{"node": "chamber_light", "mode": "on"}],
                      "ams": {"ams": [{"id": "0", "info": "2", "humidity_raw": "30", "temp": "24", "dry_time": 0, "tray": [*tray, {"id": "3"}]}],
                              "tray_exist_bits": "7", "ams_exist_bits": "1", "tray_now": "0"}}}


def serve(port: int, data: str, slow: bool) -> None:
    os.environ.update(PIXXELSPOOL_DATA=data, FILAMENT_MOCK="1")
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    sys.dont_write_bytecode = True
    signal.signal(signal.SIGTERM, lambda *a: os._exit(0))      # a restart without a farewell
    shut_network()
    import asyncio
    import uvicorn
    from filament_tool import bambu, db, homeassistant, live
    from filament_tool.api import scans, signin
    signin.password_needed = lambda *a: False       # advanced control without an app password
    homeassistant.HAThread.run = lambda self: None
    mock = bambu.MockPrinter
    ok = lambda *a, **k: {"ok": True, "reason": "", "data": {"filaments": []}}
    for name in ("control", "request", "start_print", "move_axis", "set_light"):
        if hasattr(mock, name):
            setattr(mock, name, ok)

    def run(self) -> None:      # as MockPrinter.run, but the print only goes on when an event says so
        while not self._stop:
            self._reload.clear()
            cfg = bambu.get(self.pid) or next((p for p in bambu.printers() if p["id"] == self.pid), None)
            if cfg is None or not cfg.get("on", True):
                self.raw, self.state = {}, {"status": "off", "detail": "switched off" if cfg else "not set up (optional)"}
                self.on_change({"status": "off"})
            else:
                f = db.DATA_DIR / f"mock-printer-{self.pid}.json"
                with self._lock:
                    self.raw = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
                self._serial, self.fresh = cfg.get("serial") or "", bool((self.raw.get("print") or {}).get("gcode_state"))
                self._status("connected", cfg.get("ip") or "")
                self._changed()
            self._reload.wait()
    mock.run = run
    from filament_tool.main import app
    if (Path(data) / "fill").exists():
        (Path(data) / "fill").unlink()
        db.init()
        fill()
    from filament_tool import clock_ng      # a pixel clock that is always there
    clock_ng.call = lambda r, method, path, *a, **k: {"display": {"width": 32, "height": 8}} if path.endswith("capabilities") else {"version": "1.4", "hostname": "awtrixng-affe", "wifiRssi": -50, "temperature": 21.5, "humidity": 40}
    clock_ng.probe = lambda *a, **k: clock_ng.call({}, "GET", "/api/v1/device")
    if (Path(data) / "password").exists():
        (Path(data) / "password").unlink()
        from filament_tool import auth
        auth.set_password(PASSWORD)
    trouble, wait = {"down": 0.0, "fail": 0}, random.Random(1)

    def event(e: dict) -> None:
        do, n = e["do"], int(e.get("n", 0))
        if do == "scan":
            with db.session() as c:
                known = [dict(r) for r in c.execute("SELECT tray_uid FROM spools WHERE length(tray_uid)=32 AND status<>'empty' ORDER BY id")]
                variants = [r[0] for r in c.execute("SELECT variant_id FROM products WHERE variant_id IS NOT NULL ORDER BY id")]
            kind = e.get("kind")
            if kind == "plain":
                return scans.on_tag({"plain": True, "uid": f"04AFFE{n % 5:08X}", "tray_uid": f"NFC-04AFFE{n % 5:08X}"})
            uid = known[n % len(known)]["tray_uid"] if kind == "known" and known else f"{0xAFFE0000 + n:032X}"
            return scans.on_tag({"uid": f"{n:08X}", "tray_uid": uid, "variant_id": variants[n % len(variants)], "color_rgba": "C12E1FFF", "weight_g": 1000})
        if do == "down":
            trouble["down"] = time.time() + n
        elif do == "fail":
            trouble["fail"] = 1
        elif do == "signout":       # every browser has to sign in again
            from filament_tool import auth
            with auth._lock:
                auth._save({**auth._load(), "sessions": {}})
        elif do == "password":
            from filament_tool import auth
            auth.set_password(PASSWORD)
        elif do == "printer" and live.printers:
            t = list(live.printers.values())[int(e.get("p", 0)) % len(live.printers)]
            if "status" in e:
                t.state = {**t.state, "status": e["status"]}
            with t._lock:
                pr = t.raw.setdefault("print", {})
                if "tray" in e:
                    pr.setdefault("ams", {})["tray_now"] = str(e["tray"])
                pr.update(e.get("set") or {})
            t._changed()

    async def answer(send, status: int, body: bytes) -> None:
        await send({"type": "http.response.start", "status": status, "headers": [(b"content-type", b"application/json"), (b"x-affe", b"1")]})
        await send({"type": "http.response.body", "body": body})

    async def outer(scope, receive, send):
        if scope["type"] != "http":
            return await app(scope, receive, send)
        if scope["path"] == "/__affe":
            await asyncio.to_thread(event, json.loads(urllib.request.unquote(scope["query_string"].decode())))
            return await answer(send, 200, b"{}")
        if time.time() < trouble["down"]:
            return await answer(send, 502, b"bad gateway")
        if trouble["fail"] and scope["method"] != "GET":
            trouble["fail"] = 0
            return await answer(send, 500, b"Internal Server Error")
        if slow and scope["path"] != "/api/events" and scope["path"].startswith("/api/"):      # answers come late, and not in the order they were asked for
            await asyncio.sleep(wait.choice((0, .05, .3, .9, 1.8)))
        await app(scope, receive, send)
    uvicorn.run(outer, host="127.0.0.1", port=port, log_level="warning", timeout_graceful_shutdown=1)


PASSWORD = "affe-2026"        # of the throw-away server of --start password


def files(to: Path) -> list:
    """What a file choice gets: each kind right, broken, empty and huge, whatever the choice asks for."""
    to.mkdir()
    fil = '<filament id="1" tray_info_idx="GFA00" type="PLA" color="#C12E1F" used_g="42"/>'
    for name, text in (("right.gcode.3mf", f'<config><plate><metadata key="index" value="1"/><metadata key="prediction" value="3600"/><metadata key="weight" value="42"/>{fil}</plate></config>'),
                       ("broken.gcode.3mf", "<config><plate>"), ("right.zip", "")):
        with zipfile.ZipFile(to / name, "w") as z:
            z.writestr("Metadata/slice_info.config", text)
            z.writestr("3D/3dmodel.model", "<model></model>")
    spools = [{"id": n, "remaining_weight": 500 + n, "filament": {"name": n_, "material": "PLA", "color_hex": "C12E1F", "vendor": {"name": "Bambu Lab"}, "weight": 1000}} for n, n_ in ((1, "Red"), (2, "Blue"))]
    (to / "right.json").write_text(json.dumps(spools))
    (to / "right.csv").write_text("id,remaining_weight,filament.name,filament.material,filament.vendor.name,filament.color_hex\n7,640,Green,PETG,Sunlu,00AE42\n")
    (to / "broken.json").write_text('[{"id": 1, "filament": null}, 5, {"id": "x"}]')
    (to / "broken.pdf").write_bytes(b"%PDF-1.4 " + b"x" * 5000)
    (to / "picture.png").write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(40))
    for x in ("3mf", "gcode.3mf", "pdf", "json", "zip", "db"):
        (to / f"empty.{x}").touch()
        (to / f"text.{x}").write_text("Not what it says it is.\n" * 20)
    for x in ("gcode.3mf", "pdf", "json", "zip"):
        with open(to / f"huge.{x}", "wb") as f:
            f.write(b"PK\x03\x04" if x in ("zip", "gcode.3mf") else b"%PDF-1.4 " if x == "pdf" else b"[")
            f.truncate(60 << 20)
    return sorted(x.name for x in to.iterdir())


class Server:
    def __init__(self, port: int, how: dict, source=None):
        self.port, self.url, self.how = port, f"http://127.0.0.1:{port}", how
        self.data = Path(tempfile.mkdtemp(prefix="pixxelspool-affe-"))
        self.log = self.data / "server.log"
        self.proc, self.cookie = None, ""
        if source and not how["empty"]:
            shutil.copytree(source, self.data, dirs_exist_ok=True)
            for x in ("homeassistant.json", "push.json", "vprinter.json"):
                (self.data / x).unlink(missing_ok=True)
            st = json.loads((self.data / "settings.json").read_text(encoding="utf-8"))
        else:
            st = {"cabinets": [{"key": "L", "code": "L", "name": "Storage", "label": "", "unit": "level", "rows": 5, "per_row": 8}],
                  "reserves": [{"key": "U2", "code": "Z", "name": "Reserve", "areas": 4}], "currency": "€", "archive": True}
            if not how["empty"]:
                (self.data / "fill").touch()
                (self.data / "bambu.json").write_text(json.dumps({"printers": [
                    {"id": "p1", "name": "P1S", "ip": "192.0.2.11", "serial": "01P00A000000001", "code": "00000000", "on": True},
                    {"id": "p2", "name": "A1", "ip": "192.0.2.12", "serial": "0390000000002", "code": "00000000", "on": True}]}))
                for p, name, state, pct in (("p1", "Dragon", "RUNNING", 37), ("p2", "Hook", "FINISH", 100)):
                    (self.data / f"mock-printer-{p}.json").write_text(json.dumps(report(name, state, pct, "C12E1FFF")))
        start = how.get("start")
        if start == "wizard":
            st.pop("cabinets", None)
            st.pop("reserves", None)
        self.files = files(self.data / "chosen") if start in ("files", "wizard") else []
        self.keys = {}      # the devices of --start devices
        if start == "password":
            (self.data / "password").touch()
        st.update(setup_done=start != "wizard", lang=how["lang"], lan_control=how["adv"], update_check=False, count_installs=False, find_new=False)
        (self.data / "settings.json").write_text(json.dumps(st), encoding="utf-8")

    def start(self) -> None:
        with open(self.log, "a") as out:
            self.proc = subprocess.Popen([sys.executable, __file__, "--serve", str(self.port), str(self.data), "slow" if self.how.get("slow") else "fast"], stdout=out, stderr=out)
        for _ in range(300):
            try:
                urllib.request.urlopen(self.url + "/api/auth", timeout=2).read()
                return
            except OSError:
                if self.proc.poll() is not None:
                    break
                time.sleep(.1)
        raise SystemExit("The server does not start:\n" + self.log.read_text()[-3000:])

    def stop(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(5)
            except subprocess.TimeoutExpired:
                self.proc.kill()

    def end(self) -> None:
        self.stop()
        shutil.rmtree(self.data, ignore_errors=True)

    def event(self, e: dict) -> None:
        self.call("GET", "/__affe?" + urllib.request.quote(json.dumps(e)))

    def device(self, kind: str, path: str, body: dict) -> dict:
        """What a reader, a scale or a pixel clock sends. Each is paired the first time, and again after it was removed."""
        for _ in range(2):
            if kind not in self.keys:
                code = self.call("POST", "/api/wreader/code", {}).get("code")
                self.keys[kind] = self.call("POST", "/api/wreader/pair", {"code": code, "name": f"My {kind}", "fw": "0.5.7", "hw": "T", "dev": kind}).get("token")
            got = self.call("POST", path, {"kind": kind, "fw": "0.5.7", "hw": "T", **body}, self.keys[kind] or "none")
            if got:
                return got
            self.keys.pop(kind)
        return {}

    def call(self, method: str, path: str, body=None, key: str = ""):
        """What the second device does. A refusal is fine."""
        req = urllib.request.Request(self.url + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
        if self.cookie:
            req.add_header("Cookie", self.cookie)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 401 and self.how.get("start") == "password" and not key and path != "/api/auth/login":
                try:        # the second device signs in too
                    with urllib.request.urlopen(urllib.request.Request(self.url + "/api/auth/login", data=json.dumps({"password": PASSWORD}).encode(), headers={"Content-Type": "application/json"}), timeout=10) as r:
                        self.cookie = r.headers.get("Set-Cookie", "").split(";")[0]
                except OSError:
                    return {}
                return self.call(method, path, body, " ") if self.cookie else {}
            return {}
        except (OSError, ValueError):
            return {}


# ============================================================ the page
START = """
(() => {
  const first = { seenVersion: '99.0.0', tourSeen: '1', lang: %(lang)s, theme: %(theme)s, bootAnim: '0' };
  try { for (const k in first) if (localStorage.getItem(k) === null) localStorage.setItem(k, first[k]); } catch (e) {}
  window.__bad = [];
  addEventListener('error', (e) => { if (e.message && !/^ResizeObserver loop/.test(e.message)) __bad.push('error: ' + e.message + ' @ ' + String(e.filename).split('/').pop() + ':' + e.lineno); });
  // a request that failed is said by the page itself (region.js), anything else is a mistake in the code
  addEventListener('unhandledrejection', (e) => { const r = e.reason; if (!r?.api) __bad.push('rejected: ' + (r?.message || r) + ' @ ' + String(r?.stack || '').split('\\n').slice(1, 3).map((x) => x.trim().replace(/https?:\\/\\/[^/]+\\//, '')).join(' < ')); });
  // drawn, and not in a part that is folded away
  const vis = (el) => { const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2 || !el.checkVisibility({ visibilityProperty: true })) return false;
    for (let p = el.parentElement; p; p = p.parentElement) if (p.clientHeight < 2 && p.localName !== 'label' && getComputedStyle(p).overflowY !== 'visible') return false; return true; };
  const label = (el) => (el.innerText || el.getAttribute('aria-label') || el.title || el.placeholder || '').replace(/\\s+/g, ' ').trim();
  // who it is, so that a later run finds the same one again
  const sig = (el) => {
    const d = [...el.attributes].filter((a) => a.name.startsWith('data-') && !/^data-(tip|sig|on|fit)$/.test(a.name)).map((a) => `${a.name}=${a.value.slice(0, 30)}`).slice(0, 3).join(',');
    const box = el.parentElement?.closest('[id]')?.id || '', win = el.closest('.dlg')?.className.split(' ').slice(1, 2)[0] || '';
    return [el.localName + (el.id ? '#' + el.id : ''), d || (el.id ? '' : [...el.classList].slice(0, 2).join('.')), box, win, d || el.id ? '' : label(el).replace(/\\d+/g, '#').slice(0, 24)].join('|');
  };
  const SEL = 'button,a[href],summary,select,input,textarea,label,[role=button],[role=switch],[role=tab],[role=slider],[role=option],[contenteditable=true],[tabindex="0"]';
  function targets(field) {
    const out = [], n = {}, W = innerWidth, H = innerHeight;
    for (const el of document.body.querySelectorAll(field ? 'input,textarea,select' : '*')) {
      const r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4 || r.right < 2 || r.bottom < 2 || r.left > W - 2 || r.top > H - 2) continue;
      if (!field && !el.matches(SEL) && !(getComputedStyle(el).cursor === 'pointer' && getComputedStyle(el.parentElement).cursor !== 'pointer')) continue;
      if (el.disabled || el.closest('[inert]') || !vis(el)) continue;
      const x = Math.min(W - 2, Math.max(2, (Math.max(0, r.left) + Math.min(W, r.right)) / 2)), y = Math.min(H - 2, Math.max(2, (Math.max(0, r.top) + Math.min(H, r.bottom)) / 2));
      const at = document.elementFromPoint(x, y); if (!at || !(el.contains(at) || at.closest('label')?.control === el)) continue;
      const s = sig(el), i = n[s] = (n[s] ?? -1) + 1;
      out.push({ s, i, x, y, label: label(el).slice(0, 40), type: el.type || '', win: !!el.closest('.dlgwrap, .spage, .swzoom, .pickmenu, #wizard, #tour'), drag: el.type === 'range' || el.getAttribute('role') === 'slider', href: el.localName === 'a' ? el.href : '', main: el.matches('.primary, .danger'), file: el.matches('.filebtn, #qfile, #bkrestore, #invImport, .tmfdrop, [data-tmfpick], [data-oinvp], [data-vinv], [data-vrcpt], [data-shpdf]') || !!el.querySelector?.('input[type=file]') && el.localName === 'label' });
    }
    return out;
  }
  const wins = () => [...document.querySelectorAll('.dlgwrap, .spage, .swzoom')].filter((w) => !w._gone);
  const app = () => typeof overview !== 'undefined';
  const layers = () => {
    if (!app()) return [];
    const c = document.body.classList, l = wins().map((w) => (w.querySelector('.dlg')?.className || w.className).replace(/^dlg /, '')
      + ' “' + (w.querySelector('h2,h3,p')?.innerText || '').replace(/\\s+/g, ' ').slice(0, 40) + '”');
    if (c.contains('navopen')) l.push('menu'); if (document.querySelector('#bell.open')) l.push('bell');
    if (document.querySelector('body > .pickmenu')) l.push('pickmenu'); if (document.querySelector('#ihelpPop')) l.push('help'); if (document.querySelector('#tour')) l.push('tour'); if (c.contains('wizopen')) l.push('wizard'); if (document.querySelector('#login')) l.push('login');
    if (panel || strip.want) l.push('panel');
    return l;
  };
  const BADTEXT = /\\bundefined\\b|\\bNaN\\b|\\[object |\\{\\d\\}|\\bnull\\b|Invalid Date|\\bInfinity\\b|(^|\\s)-0([.,]0+)?(\\s|$)/;
  function check() {
    const out = [], W = document.documentElement.clientWidth, H = innerHeight, add = (k, t) => { if (!out.some((x) => x[0] === k && x[1] === t)) out.push([k, t]); };
    const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let t; (t = tw.nextNode());) if (BADTEXT.test(t.data) && !t.parentElement.closest('script,style,template,pre,code') && vis(t.parentElement)) add('text', `${sig(t.parentElement)}: ${t.data.trim().slice(0, 90)}`);
    for (const el of document.querySelectorAll('[aria-label],[title],[placeholder]')) for (const a of ['aria-label', 'title', 'placeholder']) if (BADTEXT.test(el.getAttribute(a) || '') && vis(el)) add('text', `${a} ${sig(el)}: ${el.getAttribute(a).slice(0, 90)}`);
    const odd = document.querySelector('[style*="NaN"],[style*="undefined"]'); if (odd) add('text', `style ${sig(odd)}: ${odd.getAttribute('style').slice(0, 90)}`);
    for (const el of document.querySelectorAll('input:not([type=hidden]),textarea')) if (/^(undefined|NaN|null|\\[object.*)$/.test(el.value) && !el._affe && vis(el)) add('text', `value ${sig(el)}: ${el.value}`);
    if (document.documentElement.scrollWidth > W + 1 && getComputedStyle(document.documentElement).overflowX !== 'clip') add('wide', `page ${document.documentElement.scrollWidth} in ${W}`);
    if (scrollX) add('wide', 'page moved sideways');
    const top = wins().filter((w) => w.matches('.dlgwrap')).pop() || wins().pop();
    for (const el of (top || document.body).querySelectorAll('button,a[href],[role=button],input:not([type=hidden]),select')) {
      const r = el.getBoundingClientRect(), cs = getComputedStyle(el); if (r.width < 4 || r.height < 4 || !vis(el) || el.closest('[inert],[aria-hidden=true]')) continue;
      if (el.localName === 'button' && !label(el) && !el.getAttribute('aria-labelledby') && !el.labels?.length) add(el.querySelector('svg,img,span,i') || cs.backgroundImage !== 'none' || cs.backgroundColor !== 'rgba(0, 0, 0, 0)' ? 'noname' : 'emptybutton', sig(el));
      if (r.right > W + 3 || r.left < -3) {      // beside the screen, and nothing around it can be moved sideways
        let p = el.parentElement, can = false; for (; p && p !== document.documentElement; p = p.parentElement) { const o = getComputedStyle(p); if (/(auto|scroll|hidden|clip)/.test(o.overflowX) && p !== document.body) { can = true; break; } if (o.position === 'fixed' && r.left > W) { can = true; break; } }
        if (!can) add('outside', `${sig(el)} ${Math.round(r.left)}..${Math.round(r.right)} of ${W}`);
      }
      // reachable up and down: in the window nothing scrolls, and it lies beyond the edge
      if (top && (r.top > H + 2 || r.bottom < -2)) { let p = el, can = false; for (; p && p !== top.parentElement; p = p.parentElement) if (p.scrollHeight > p.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(p).overflowY)) { can = true; break; } if (!can) add('outside', `${sig(el)} ${Math.round(r.top)} below ${H}`); }
    }
    // something nobody sees takes the taps
    for (const [fx, fy] of [[.5, .5], [.25, .3], [.75, .3], [.25, .7], [.75, .7], [.5, .15], [.5, .9]]) {
      const el = document.elementFromPoint(W * fx, H * fy); if (!el || el === document.body || el === document.documentElement) continue;
      const r = el.getBoundingClientRect(); if (r.width * r.height < W * H * .3) continue;
      let o = 1; for (let p = el; p; p = p.parentElement) o *= +getComputedStyle(p).opacity; if (o < .05) { add('invisible', sig(el)); continue; }
      const cs = getComputedStyle(el); if (/fixed|absolute/.test(cs.position) && !el.innerText?.trim() && !el.children.length && cs.backgroundImage === 'none' && /rgba\\(.*, 0\\)/.test(cs.backgroundColor) && (cs.backdropFilter || 'none') === 'none') add('invisible', sig(el));
    }
    // a button that shows through what lies over it and takes its taps
    const solid = (e) => { const c = getComputedStyle(e), a = c.backgroundColor.match(/[,/] *([\\d.]+)\\)$/); return c.backgroundImage !== 'none' || (c.backdropFilter || 'none') !== 'none' || (/^rgb\\(|^color\\((?!.*\\/)/.test(c.backgroundColor) ? true : a ? +a[1] > .4 : false); };
    if (!top) for (const el of document.querySelectorAll('button')) {
      const r = el.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; if (r.width < 8 || x < 0 || y < 0 || x > W || y > H || !vis(el) || el.closest('[inert],[aria-hidden=true]') || getComputedStyle(el).pointerEvents === 'none') continue;
      const at = document.elementFromPoint(x, y); if (!at || at.contains(el) || el.contains(at) || at.closest('label')?.control === el) continue;
      let o = 1; for (let p = el; p; p = p.parentElement) o *= +getComputedStyle(p).opacity; if (o < .1) continue;
      let hid = false; for (const c of document.elementsFromPoint(x, y)) { if (c.contains(el) || el.contains(c)) break; if (solid(c)) hid = true; }
      for (let p = at; p && !p.contains(el); p = p.parentElement) if (solid(p) || /fixed|sticky/.test(getComputedStyle(p).position) || p.localName === 'img' || p.localName === 'video') { hid = true; break; }
      let cut = false; for (let p = el.parentElement; p && !p.contains(at); p = p.parentElement) { const q = p.getBoundingClientRect(); if (getComputedStyle(p).overflowY !== 'visible' && (y < q.top || y > q.bottom || x < q.left || x > q.right)) { cut = true; break; } }
      if (!hid && !cut) add('covered', `${sig(el)} by ${sig(at)}`);
    }
    if (app() && !layers().length) for (const el of [document.documentElement, document.body]) if (/hidden/.test(getComputedStyle(el).overflowY) && document.documentElement.scrollHeight > H + 40) add('noscroll', `${el.localName} overflow hidden, body.${document.body.className}`);
    return out;
  }
  const locked = (on) => [...document.querySelectorAll('button,input,select')].filter((x) => x.disabled !== !!on && vis(x)).map(sig);      // on: those that can be used
  const words = () => { const v = document.getElementById(view); return (v?.innerText || '').split('\\n').map((x) => x.replace(/\\s+/g, ' ').trim()).filter((x) => x && !/\\d?\\d:\\d\\d|\\bmin\\b|Sek|sec|gerade|just now/.test(x)); };
  // the parts of the page asked for again as they are when it is opened: nothing may look different then
  async function anew() {
    await refresh(); await Promise.all([['shop', () => (loadOrders(), loadPrices())], ['statsview', () => loadStatsView()], ['print', () => (loadQueue(), typeof prnLog !== 'undefined' && prnLog && loadPrnLog(false, true), arcData && loadArchive())]].map(([v, f]) => v === view && f()));
  }
  window.__affe = { ready: () => !app() || !!overview || !!document.querySelector('#login'), targets, layers, check, locked, words, anew, find: (s, i) => { const l = targets(false).concat(targets(true)).filter((x) => x.s === s); return l[i] || l[0] || null; } };
})();
"""

GOOD = {"": ["Test", "PLA Rot", "12"], "number": ["1", "12", "250"], "decimal": ["12,5", "250", "1000"]}
NONSENSE = ["-5", "0", "999999999", "abc", "1e9", "1,2,3", "ä" * 300, "<b>x</b>\"'&", " ", "", "12.12.2099", "🧵🧵", "{x}", "%s"]
VIEWS = ["storage", "print", "shop", "catalog", "statsview", "tools"]


# the parts --start leads to: what opens them (in the page), one of them every few steps
PARTS = {"files": ["openOpt('backuptool')", "openOpt('spoolmantool')", "showView('print')", "showView('print'); openListDlg('tmf')", "showView('storage'); openListDlg('imgpick')", "openOpt('ordertool')"],
         "password": ["openOpt('authtool')", "openOpt('systool')", "openOpt('backuptool')", "showView('storage')", "showView('shop')", "openOpt('spoolmantool')", "openOpt('langtool')"],
         "devices": ["openOpt('readertool')", "openOpt('readertool')", "openOpt('bambutool')", "showView('storage')", "showView('print')"],
         "labels": ["slots", "spools", "colors"]}


def choose(rng: random.Random, page, how: dict, seen: dict) -> dict:
    """The next step, written down so that it can be played again."""
    start = how.get("start")
    if start == "password" and rng.random() < .5 and page.evaluate("!!document.querySelector('#login')"):
        return {"do": "signin"}
    if start and rng.random() < (.18 if start == "files" else .09):
        if start != "wizard" and rng.random() < .7:
            return {"do": "part", "p": rng.choice(PARTS[start])}
        return {"do": "reload"}
    if start == "wizard" and rng.random() < .25 and page.evaluate("typeof wiz !== 'undefined' && wiz.open && !winTop()"):      # on through all of its steps
        s = rng.choice(["wiznext", "wiznext", "wiznext", "wizback"])
        return {"do": "click", "s": page.evaluate("(s) => __affe.targets(false).find((t) => t.s.startsWith(`button#${s}|`))?.s || ''", s), "i": 0, "label": s, "file": rng.randrange(1000)}
    kinds = {"click": 56, "type": 11, "scroll": 6, "escape": 4, "back": 3, "swipe": 4, "view": 5, "event": 9, "size": 1.5, "leave": 3, "rest": 2}
    if start == "labels":
        kinds.update(type=30, event=2)
    if page.evaluate("__affe.layers().length"):      # things happen while somebody is in the middle of something
        kinds.update(event=14, view=0)
    k = rng.choices(list(kinds), kinds.values())[0]
    if k in ("click", "type"):
        ts = page.evaluate("(f) => __affe.targets(f)", k == "type")
        if k == "type":
            ts = [t for t in ts if t["type"] not in ("checkbox", "radio", "file", "button", "submit")]
        ts = [t for t in ts if not t["href"] or t["href"].startswith("http://127.0.0.1")]
        if not ts:
            return {"do": "scroll", "dy": rng.choice([-500, 600])}
        if start == "files" and rng.random() < .5:
            ts = [t for t in ts if t["file"]] or ts
        # what was not touched yet comes first, and what lies in an open window
        t = rng.choices(ts, [(3 if t["win"] else 1) * (2 if t["main"] else 1) * (6 if t["file"] and start == "files" else 1) / (1 + 2 * seen.get(t["s"], 0)) for t in ts])[0]
        seen[t["s"]] = seen.get(t["s"], 0) + 1
        a = {"do": k, "s": t["s"], "i": t["i"], "label": t["label"]}
        if k == "click":
            if t["type"] == "file":
                return {"do": "escape"}
            if start in ("files", "wizard"):       # taken when a file is asked for
                a["file"] = rng.randrange(1000)
            if t["drag"]:
                a.update(do="drag", dx=rng.choice([-160, -60, 60, 160]))
            elif rng.random() < .06:
                a["twice"] = True
            elif rng.random() < .2:
                a["quick"] = True       # the next step follows at once
            return a
        if t["type"].startswith("select"):
            return {**a, "do": "pick", "n": rng.randrange(20)}
        if t["type"] == "range":
            return {**a, "do": "drag", "dx": rng.choice([-160, -60, 60, 160])}
        a["text"] = PASSWORD if t["type"] == "password" and rng.random() < .7 else rng.choice(NONSENSE) if rng.random() < .55 else rng.choice(sum(GOOD.values(), []))
        if t["type"] == "number" and rng.random() < .3:       # letters do not get into such a field, nothing at all does
            a["text"] = ""
        a["end"] = rng.choice(["", "Enter", "Tab", "Tab"])
        return a
    if k == "scroll":
        return {"do": k, "dy": rng.choice([-900, -400, 300, 700, 1500])}
    if k == "swipe":
        return {"do": k, "dx": rng.choice([-220, 220, 0, 0]), "dy": rng.choice([-300, 300]), "x": rng.uniform(.2, .8), "y": rng.uniform(.2, .95)}
    if k == "view" and start == "labels":
        return {"do": "part", "p": rng.choice(PARTS[start])}
    if k == "view":
        return {"do": k, "v": rng.choice(VIEWS)}
    if k == "size":
        return {"do": k, "n": rng.randrange(3)}
    if k == "event":
        return {"do": k, **(also(rng, start) if start and rng.random() < .6 else happen(rng))}
    return {"do": k}


def also(rng: random.Random, start: str) -> dict:
    """What happens around the part --start leads to."""
    n = rng.randrange(1000)
    uid, grams = f"04AFFE{n % 4:08X}", rng.choice([0, 3, 240, 251, 780, 1250, -12, 19999])
    if start == "wizard":
        return {"other": rng.choice(["done"] + ["country", "storage", "settings"] * 4), "n": n}
    if start == "password":
        return {"e": {"do": "signout"}}
    if start != "devices":
        return happen(rng)
    return rng.choice([
        {"dev": "reader", "path": "/api/wreader/scan", "b": {"uid": uid}}, {"dev": "reader", "path": "/api/wreader/scan", "b": {"uid": uid, "written": rng.choice(["ok", "failed", "small"])}},
        {"dev": "reader", "path": "/api/wreader/scan", "b": {"uid": "zz"}},
        {"dev": "reader", "path": "/api/wreader/hello", "b": {"battery": rng.choice([3, 55, 100]), "nfc": rng.random() < .7, "shaky": rng.random() < .2, "sleeping": rng.random() < .3, "rssi": -60}},
        *[{"dev": "scale", "path": "/api/wreader/hello", "b": {"grams": grams, "on": grams > 20, "steady": rng.random() < .7, "cell": rng.choice(["ok", "ok", "ok", "none", "range"]), "calibrated": rng.random() < .8, "nfc": True}}] * 3,
        *[{"dev": "scale", "path": "/api/wreader/weight", "b": {"uid": uid, "grams": grams}}] * 2, {"dev": "scale", "path": "/api/wreader/scan", "b": {"uid": uid}},
        {"other": "clock", "n": n}, {"other": "unpair", "n": n}])


def happen(rng: random.Random) -> dict:
    p, n = rng.randrange(2), rng.randrange(1000)
    pr = lambda **k: {"e": {"do": "printer", "p": p, **k}}
    return rng.choice([
        {"e": {"do": "scan", "kind": "known", "n": n}}, {"e": {"do": "scan", "kind": "known", "n": n}}, {"e": {"do": "scan", "kind": "new", "n": n}}, {"e": {"do": "scan", "kind": "plain", "n": n}},
        pr(set={"gcode_state": "RUNNING", "subtask_name": f"Print {n}", "task_id": str(n), "subtask_id": str(n), "mc_percent": 3, "layer_num": 1, "print_error": 0}, tray=0),
        pr(set={"mc_percent": 55, "layer_num": 50}, tray=rng.randrange(3)), pr(set={"gcode_state": "PAUSE", "print_error": 50364420}),
        pr(set={"gcode_state": "FINISH", "mc_percent": 100}), pr(set={"gcode_state": "FAILED"}), pr(status="disconnected"), pr(status="connected"),
        *[{"other": x, "n": n} for x in ("empty", "delete", "move", "percent", "settings", "list", "batch", "audit", "stop", "queue")],
        {"e": {"do": "fail"}}, {"e": {"do": "down", "n": 2}}, {"restart": True}])


def second_device(srv: Server, what: str, n: int) -> None:
    ov = srv.call("GET", "/api/overview")
    found = []

    def walk(x):
        if isinstance(x, list):
            [walk(y) for y in x]
        elif isinstance(x, dict):
            if "tray_uid" in x and "line" in x and x.get("id"):
                found.append(x["id"])
            [walk(y) for y in x.values()]
    walk(ov)
    sid = sorted(set(found))[n % len(set(found))] if found else 0
    prods = srv.call("GET", "/api/products")
    prods = prods if isinstance(prods, list) else next((v for v in prods.values() if isinstance(v, list)), []) if prods else []
    calls = {"empty": ("POST", f"/api/spools/{sid}/empty", {}), "delete": ("DELETE", f"/api/spools/{sid}", None),
             "move": ("POST", f"/api/spools/{sid}/move", {"slot_id": f"L{1 + n % 5}-{1 + n % 8}"}), "percent": ("PATCH", f"/api/spools/{sid}", {"remain_pct": n % 100}),
             "settings": ("PUT", "/api/settings", {"low_remain_pct": 1 + n % 20, "show_reach": bool(n % 2)}),
             "list": ("POST", "/api/shoplist", {"id": prods[n % len(prods)].get("id") if prods and isinstance(prods[0], dict) else 1, "qty": n % 4}),
             "batch": ("POST", "/api/batch/start", {}), "audit": ("POST", "/api/audit/start", {}), "stop": ("POST", "/api/audit/stop" if n % 2 else "/api/batch/cancel", {}),
             "queue": ("POST", "/api/queue/next", {}), "done": ("POST", "/api/setup/done", None), "country": ("PUT", "/api/settings", {"country": ("FR", "US", "NL")[n % 3]}),
             "storage": ("PUT", "/api/settings", {"theme": "auto"}), "clock": ("POST", "/api/wreader/ng", {"host": f"192.0.2.{50 + n % 2}", "name": "My clock"})}
    if what == "unpair":
        rs = srv.call("GET", "/api/wreader").get("readers") or []
        return srv.call("DELETE", f"/api/wreader/{rs[n % len(rs)]['id']}") if rs else None
    srv.call(*calls[what])


class Run:
    def __init__(self, browser, srv: Server, how: dict):
        self.srv, self.how, self.hits, self.api, self.said, self.seen, self.chosen = srv, how, [], [], set(), set(), []
        w, h = (390, 844) if how["phone"] else (1280, 900)
        self.sizes = [(w, h), (844, 390) if how["phone"] else (1000, 700), (360, 640) if how["phone"] else (760, 900)]
        self.ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=how["phone"], is_mobile=how["phone"], locale="de-DE" if how["lang"] == "de" else "en-US",
                                       color_scheme=how["theme"], accept_downloads=False, reduced_motion="reduce")
        self.ctx.add_init_script(START % {"lang": json.dumps(how["lang"]), "theme": json.dumps(how["theme"])})
        self.ctx.route(lambda u: not u.startswith((srv.url, "data:", "blob:")), lambda r: r.abort())
        self.page = p = self.ctx.new_page()
        self.ctx.on("page", lambda x: x is p or x.close())
        p.on("dialog", lambda d: d.accept())
        p.on("response", self.response)
        self.file, self.first = None, srv.url + ("/labels" if how.get("start") == "labels" else "")
        if srv.files:
            p.on("filechooser", self.choose_file)
        p.goto(self.first)
        p.wait_for_function("window.__affe && __affe.ready()", timeout=20000)
        p.wait_for_timeout(600)

    def choose_file(self, ch) -> None:
        if self.file is None:
            return
        names = self.srv.files
        n = 1 + self.file % 3 if ch.is_multiple() else 1
        self.chosen.append([names[(self.file * (k + 1)) % len(names)] for k in range(n)])
        ch.set_files([str(self.srv.data / "chosen" / x) for x in self.chosen[-1]])

    def response(self, r) -> None:
        if r.status >= 400 and not r.headers.get("x-affe"):
            path = re.sub(r"\d+|[0-9a-f]{12,}", "#", r.url.split("?")[0].replace(self.srv.url, ""))
            try:
                text = r.text()[:160] if r.status not in (404,) or "/api/" in path else ""
            except Exception:       # the page went on meanwhile
                text = ""
            self.api.append((r.status, r.request.method, path, text))

    def hit(self, kind: str, what: str) -> None:
        if (kind, what) not in self.said:
            self.said.add((kind, what))
            self.hits.append({"kind": kind, "what": what, "step": self.at})

    # ------------------------------------------------ one step
    def do(self, a: dict) -> bool:
        p, do = self.page, a["do"]
        if do in ("click", "type", "drag", "pick"):
            self.file = a.get("file")
            t = p.evaluate("([s, i]) => __affe.find(s, i)", [a["s"], a["i"]])
            if not t:
                return False
            x, y = t["x"], t["y"]
            if do == "drag":
                p.mouse.move(x, y); p.mouse.down(); p.mouse.move(x + a["dx"] / 2, y); p.mouse.move(x + a["dx"], y); p.mouse.up()
            elif do == "pick":
                p.evaluate("""([x, y, n]) => { const s = document.elementFromPoint(x, y)?.closest('select'); if (!s) return; const o = [...s.options].filter((q) => !q.disabled);
                    if (o.length) { s.focus(); s.value = o[n % o.length].value; s.dispatchEvent(new Event('input', { bubbles: true })); s.dispatchEvent(new Event('change', { bubbles: true })); } }""", [x, y, a["n"]])
            else:
                tap = p.touchscreen.tap if self.how["phone"] else p.mouse.click
                tap(x, y)
                if a.get("twice"):
                    p.wait_for_timeout(60); tap(x, y)
            if do == "type":
                p.wait_for_timeout(80)
                if not p.evaluate("() => { const e = document.activeElement; if (!e?.matches('input,textarea')) return false; e._affe = true; e.select?.(); return true; }"):
                    return True
                p.keyboard.insert_text(a["text"]) if a["text"] else p.keyboard.press("Delete")
                if a["end"]:
                    p.keyboard.press(a["end"])
        elif do == "scroll":
            p.mouse.wheel(0, a["dy"])
        elif do == "escape":
            p.keyboard.press("Escape")
        elif do == "back":
            self.back()
        elif do == "swipe":
            self.swipe(a)
        elif do == "part":
            if self.how["start"] == "labels":
                p.goto(self.srv.url + "/labels?mode=" + a["p"])
            elif p.evaluate("__affe.layers().some((x) => x !== 'panel' || innerWidth <= 700)"):
                return False
            else:
                p.evaluate("(x) => { (0, eval)(x); }", a["p"]); p.wait_for_timeout(400)
        elif do == "reload":
            self.reload()
        elif do == "signin":
            self.signin()
        elif do == "view":
            if p.evaluate("typeof showView !== 'function' || __affe.layers().some((x) => x !== 'panel' || innerWidth <= 700)"):      # nobody reaches the tabs with a window over them
                return False
            p.evaluate("(v) => showView(v)", a["v"]); p.wait_for_timeout(250)
        elif do == "size":
            w, h = self.sizes[a["n"]]; p.set_viewport_size({"width": w, "height": h})
        elif do == "event":
            self.event(a)
        elif do == "leave":
            self.leave()
            self.api[:] = [x for x in self.api if x[0] >= 500]        # (a refusal stood in a window that is closed now)
        elif do == "rest":
            self.rest()
        return True

    def back(self) -> None:
        self.page.evaluate("history.back()"); self.page.wait_for_timeout(350)
        self.home()

    def home(self) -> None:
        """Back went past the first page, or a link led elsewhere: open it again."""
        p = self.page
        if p.url.startswith(self.srv.url + "/") and p.evaluate("typeof __affe !== 'undefined' && (typeof overview !== 'undefined' || location.pathname === '/labels')"):
            return
        for wait in (6000, 6000, 20000):        # the server may just be away
            p.goto(self.first)
            try:
                return p.wait_for_function("window.__affe && __affe.ready()", timeout=wait)
            except Exception:
                if wait == 20000:
                    raise

    def reload(self) -> None:
        """Loaded again: the first setup goes on at its step, and a choice on the page for labels stays."""
        p = self.page
        where = """() => typeof wiz !== 'undefined' && wiz.open && !SET().setup_done ? document.querySelector('#wizstep').textContent : typeof S !== 'undefined' && typeof MODE !== 'undefined' ? MODE + JSON.stringify(S) : ''"""
        was = p.evaluate(where)
        p.reload(); p.wait_for_timeout(1500); self.home()
        for _ in range(20):
            now = p.evaluate(where)
            if not was or now:
                break
            p.wait_for_timeout(300)
        if was and now != was and not p.evaluate("typeof SET === 'function' && !!SET()?.setup_done"):
            self.hit("reload", re.sub(r"\d+", "#", f"{was[:60]} -> {now[:60]}"))

    def signin(self) -> None:
        """The right password lets in, and the page is there again."""
        p = self.page
        self.srv.event({"do": "password"})
        p.evaluate("() => { const l = document.querySelector('#login'); if (l) { l.dataset.mode = ''; showLogin(false); } }")
        if not p.evaluate("!!document.querySelector('#login')"):
            return
        if not p.evaluate("(() => { const r = document.querySelector('#lgpw').getBoundingClientRect(); return !!document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.closest('#login'); })()"):
            self.hit("signin", "something lies over the page with the password: " + ", ".join(x.split(" “")[0] for x in p.evaluate("__affe.layers()")))
        p.fill("#lgpw", PASSWORD); p.keyboard.press("Enter")
        try:
            p.wait_for_function("window.__affe && !document.querySelector('#login') && overview", timeout=9000)
            self.api.clear()        # what was refused before
        except Exception:
            self.hit("signin", f"the right password does not let in ({', '.join(x.split(' “')[0] for x in p.evaluate('__affe.layers()'))}): " + p.evaluate("document.querySelector('#lgmsg')?.textContent || ''")[:80])
            self.home()

    def swipe(self, a: dict) -> None:
        w, h = self.page.viewport_size["width"], self.page.viewport_size["height"]
        x, y = a["x"] * w, a["y"] * h
        if not self.how["phone"]:
            return self.page.mouse.wheel(-a["dx"], -a["dy"])
        cdp = self.ctx.new_cdp_session(self.page)
        send = lambda typ, pts: cdp.send("Input.dispatchTouchEvent", {"type": typ, "touchPoints": pts})
        send("touchStart", [{"x": x, "y": y}])
        for i in range(1, 7):
            send("touchMove", [{"x": min(w - 1, max(0, x + a["dx"] * i / 6)), "y": min(h - 1, max(0, y + (0 if a["dx"] else a["dy"]) * i / 6))}]); time.sleep(.016)
        send("touchEnd", []); cdp.detach()

    def event(self, a: dict) -> None:
        n = self.page.evaluate("__affe.layers()")
        if a.get("restart"):
            self.srv.stop(); self.srv.start(); self.page.wait_for_timeout(3500)
        elif "dev" in a:
            self.srv.device(a["dev"], a["path"], a["b"])
        elif "other" in a:
            second_device(self.srv, a["other"], a["n"])
        else:
            self.srv.event(a["e"])
        self.page.wait_for_timeout(700)
        new = [x for x in self.page.evaluate("__affe.layers()") if x not in n]
        if n and new and any("“" in x for x in n) and any("“" in x for x in new) and "login" not in new:       # opened by nobody, over a window somebody has open
            now = self.page.evaluate("__affe.layers()")
            if len(now) > len(n):
                self.hit("two", re.sub(r"\d+", "#", f"{n[-1]} <- {new[-1]}"))

    def leave(self) -> None:
        """Out of everything that is open: Escape, then the ×, then back, then any button. And then the page scrolls."""
        p, n = self.page, 0
        if self.how.get("start") == "labels" or p.evaluate("!!document.querySelector('#login') || !!wiz.open && !wiz.again"):      # nothing to leave, or no way out but through it
            return
        layers = lambda: p.evaluate("__affe.layers()")
        was = layers()
        while layers() and n < 7:
            p.keyboard.press("Escape"); p.wait_for_timeout(330); n += 1
        for _ in range(4):
            if not layers():
                break
            p.evaluate("() => { const w = [...document.querySelectorAll('.dlgwrap, .spage, .swzoom')].filter((x) => !x._gone).pop(); (w || document).querySelector('[data-ox], [data-dc], .sheetx, .danger, #wizclose')?.click(); }")
            p.wait_for_timeout(400)
        if layers():
            self.back()
        if layers():
            self.hit("noexit", re.sub(r"\d+", "#", f"{layers()[-1]} (was {was[-1] if was else '-'})"))
            self.page.reload(); p.wait_for_timeout(1500)
            return
        p.evaluate("document.activeElement?.blur()")
        room = p.evaluate("[scrollY, document.documentElement.scrollHeight - innerHeight]")
        if room[1] > 80:
            p.mouse.move(p.viewport_size["width"] / 2, p.viewport_size["height"] * .45)
            for dy in ((-400, 400) if room[0] > 60 else (400, -400)):
                p.mouse.wheel(0, dy); p.wait_for_timeout(450)
                if abs(p.evaluate("scrollY") - room[0]) > 5:
                    return
            if p.evaluate("(() => { let e = document.elementFromPoint(innerWidth / 2, innerHeight * .45); for (; e && e !== document.body; e = e.parentElement) if (e.scrollHeight > e.clientHeight + 2 && /auto|scroll/.test(getComputedStyle(e).overflowY)) return true; return false; })()"):
                return
            self.hit("noscroll", p.evaluate("view + ', body.' + document.body.className"))

    def rest(self) -> None:
        """Nobody does anything for a while: what the page shows is what the server says."""
        p = self.page
        if self.how.get("start") == "labels" or p.evaluate("!!document.querySelector('#login') || !!wiz.open"):
            return
        if p.evaluate("__affe.layers().length"):
            self.leave()
        p.evaluate("document.activeElement?.blur()")
        p.wait_for_timeout(1200)
        old, v = p.evaluate("__affe.words()"), p.evaluate("view")
        try:
            p.evaluate("__affe.anew()")
        except Exception:       # the server is away
            return
        p.wait_for_timeout(700)
        new = p.evaluate("__affe.words()")
        gone, come = [x for x in old if x not in new], [x for x in new if x not in old]
        if gone or come:
            self.hit("stale", f"{v}: " + re.sub(r"\d+", "#", f"{gone[:3]} -> {come[:3]}"))
            return
        if v in ("tools", "catalog") or p.evaluate("!!(pick || selMode || SORT.on || batch?.active || audit?.active)"):      # they open at their first page; something is under way that a reload ends
            return
        # and as after a reload; what is only folded or chosen differently shows as more or fewer lines, not as other ones
        p.reload(); p.wait_for_timeout(1500); self.home()
        p.evaluate("(v) => view === v || showView(v)", v); p.wait_for_timeout(6000 if self.how["slow"] else 1200)
        new = p.evaluate("__affe.words()")
        gone, come = [x for x in old if x not in new], [x for x in new if x not in old]
        if gone and come:
            self.hit("reload", f"{v}: " + re.sub(r"\d+", "#", f"{gone[:3]} -> {come[:3]}"))

    # ------------------------------------------------ after a step
    def check(self, a: dict, usable: list, failed: bool) -> None:
        p = self.page
        for b in p.evaluate("window.__bad?.splice(0) || []"):
            self.hit("js", re.sub(r"\b\d{2,}\b(?!:)", "#", b))
        self.seen.update(x.split(" ")[0] for x in p.evaluate("[typeof view === 'undefined' ? location.pathname + new URLSearchParams(location.search).get('mode') : view, ...(typeof wiz !== 'undefined' && wiz.open ? ['wizard-' + wiz.i] : []), ...__affe.layers().map((x) => x.split(' “')[0].replace(/ (lowwin|simple|stack|in)\\b/g, '').replace(/ /g, '.'))]"))
        bad = p.evaluate("__affe.check()")
        if bad:      # only what stays
            p.wait_for_timeout(700); self.home()
            again = [x[1] if x[0] not in ("wide", "outside") else x[0] for x in p.evaluate("__affe.check()")]
            for k, t in bad:
                if t in again or k in again:
                    self.hit(k, re.sub(r"\d+", "#", t))
        for status, method, path, text in self.api:
            if status == 401 and p.evaluate("!!document.querySelector('#login')") or path == "/api/auth/login":
                continue        # signed out, and the page asks for the password
            if status == 401 and method != "GET" and self.how.get("start") == "password":
                self.hit("signin", f"signed out, and nobody asks for the password: {method} {path}")
                continue
            if status == 404 and method == "GET" and re.search("thumb|picture|image", path):
                continue        # there is none, the page draws its own
            if "CancelledError" in text or "graceful shutdown" in self.srv.log.read_text(errors="replace")[-6000:] and status == 500:
                continue        # asked for in the moment of the restart
            if status >= 500 or status in (404, 405, 422):
                lines = [x for x in self.srv.log.read_text(errors="replace").splitlines() if x and x[0].isalpha() and "Error" in x] if status >= 500 else []
                self.hit("answer", f"{status} {method} {path} {re.sub(chr(92) + 'd+', '#', lines[-1] if lines else text)[:120]}")
            elif method != "GET":       # refused: somebody has to be told why
                try:
                    msg = json.loads(text + ("" if text.endswith("}") else '"}')).get("error", "")
                except (ValueError, AttributeError):
                    msg = ""
                shown = p.evaluate("(m) => { const t = document.body.innerText; return t.includes(m) || t.includes(typeof tr === 'function' ? tr(m) : m) || !(document.querySelector('#toast')?.hidden ?? true); }", msg)
                if not shown:
                    self.hit("silent", f"{status} {method} {path} {re.sub(chr(92) + 'd+', '#', msg)[:90]}")
        self.api.clear()
        if failed:
            p.wait_for_timeout(3000)
            now = p.evaluate("__affe.locked()")
            for x in now:
                if x in usable:
                    self.hit("locked", x)

    def play(self, steps, record: list, until: float = 1e18) -> None:
        failing = False
        for self.at, a in enumerate(steps):
            if time.time() > until or self.stop in self.said:
                break
            record.append(a)
            usable = self.page.evaluate("__affe.locked(true)") if failing else []
            n = len(self.api)
            try:
                self.do(a)
                if a.get("quick"):
                    self.page.wait_for_timeout(40)
                    continue
                self.page.wait_for_timeout(200)
                self.home()
                failed = failing and a["do"] in ("click", "type") or any(x[0] >= 400 and x[1] != "GET" for x in self.api[n:])
                self.check(a, usable, failed and failing)
            except Exception as e:
                if "Execution context was destroyed" in str(e) or "navigation" in str(e):
                    self.page.wait_for_timeout(1500); self.home()
                else:
                    self.hit("tool", f"{type(e).__name__} {str(e)[:200]}")
                    self.page.goto(self.srv.url); self.page.wait_for_timeout(1500)
            failing = a["do"] == "event" and (a.get("e") or {}).get("do") == "fail" or failing and a["do"] not in ("click", "type")

    def end(self) -> None:
        self.ctx.close()


def steps(rng, run: Run):
    seen = {}
    while True:
        try:
            a = choose(rng, run.page, run.how, seen)
        except Exception as e:
            if "Execution context was destroyed" not in str(e) and "__affe" not in str(e):
                raise
            run.page.wait_for_timeout(1500); run.home()       # the page was just loading anew (another language)
            continue
        yield a


def how_of(seed: int, o) -> dict:
    r = random.Random(f"how {seed}")
    pick = lambda given, *xs: (lambda x: x if given is None else given)(r.choice(xs))
    return {"phone": pick(o.phone, True, False), "lang": pick(o.lang, "de", "en"), "theme": pick(o.theme, "light", "dark"),
            **({"start": o.start} if o.start else {}), "adv": pick(o.adv, True, False), "empty": pick(o.empty, False, False, False, True), "slow": pick(o.slow, True, False)}


def one(browser, o, how: dict, actions=None, seed: int = 0, seconds: float = 55, stop=None) -> tuple:
    srv = Server(o.port, how, o.data)
    try:
        srv.start()
        run, done = Run(browser, srv, how), []
        run.at, run.stop = -1, stop
        try:
            run.play(actions if actions is not None else steps(random.Random(seed), run), done, time.time() + seconds)
        finally:
            run.end()
        one.seen = getattr(one, "seen", set()) | run.seen
        one.files = getattr(one, "files", []) + [x for c in run.chosen for x in c]
        return run.hits, done
    finally:
        srv.end()


def cut(browser, o, find: dict) -> list:
    """The shortest way to the same find: first the end of it, then without each step. Four minutes at most."""
    key, todo, until = (find["kind"], find["what"]), find["steps"], time.time() + 240
    same = lambda acts: time.time() < until and any((h["kind"], h["what"]) == key for h in one(browser, o, find["how"], acts, stop=key)[0])
    n = 1
    while n < len(todo) and not same(todo[-n:]):
        n *= 2
    if n >= len(todo) and not same(todo):
        return []       # it was the moment, not the steps
    todo, size = todo[-n:], max(1, min(n, len(todo)) // 2)
    while size:
        i = 0
        while i < len(todo) and len(todo) > 1:
            less = todo[:i] + todo[i + size:]
            if less and same(less):
                todo = less
            else:
                i += size
        size //= 2
    return todo


def say(a: dict) -> str:
    return " ".join(str(x) for x in (a["do"], a.get("label") or "", f"[{a['s']}]" if "s" in a else "", {k: v for k, v in a.items() if k not in ("do", "s", "i", "label")} or "") if x != "")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--serve", nargs=3, help=argparse.SUPPRESS)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--seconds", type=float, default=55, help="for each run")
    ap.add_argument("--port", type=int, default=8681)
    ap.add_argument("--data", help="start from a copy of this data folder")
    ap.add_argument("--out", default=str(ROOT / ".devdata" / "affe"), help="where the finds are written")
    ap.add_argument("--browser", help="path of the browser, when Playwright has none of its own")
    ap.add_argument("--start", choices=("wizard", "files", "labels", "password", "devices"), help="begin in this part and come back to it")
    ap.add_argument("--phone", action="store_true", default=None)
    ap.add_argument("--pc", dest="phone", action="store_false")
    ap.add_argument("--lang", choices=("de", "en", "fr", "es", "nl"))
    ap.add_argument("--theme", choices=("light", "dark"))
    ap.add_argument("--adv", type=int, choices=(0, 1))
    ap.add_argument("--empty", type=int, choices=(0, 1))
    ap.add_argument("--slow", type=int, choices=(0, 1), help="answers of the server come late")
    ap.add_argument("--replay", nargs="+", help="play these finds again")
    ap.add_argument("--cut", action="store_true", help="shorten every new find to the fewest steps")
    ap.add_argument("--show", action="store_true", help="with a window")
    o = ap.parse_args()
    if o.serve:
        serve(int(o.serve[0]), o.serve[1], o.serve[2] == "slow")
        return 0
    o.adv, o.empty, o.slow = (None if x is None else bool(x) for x in (o.adv, o.empty, o.slow))
    from playwright.sync_api import sync_playwright
    out = Path(o.out)
    out.mkdir(parents=True, exist_ok=True)
    new = 0
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=not o.show, executable_path=o.browser, args=["--mute-audio", "--host-resolver-rules=MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"])
        if o.replay:
            for f in o.replay:
                find = json.loads(Path(f).read_text(encoding="utf-8"))
                if o.cut:
                    find["steps"] = cut(browser, o, find) or find["steps"]
                    find["cut"] = True
                    Path(f).write_text(json.dumps(find, ensure_ascii=False, indent=1), encoding="utf-8")
                hits, _ = one(browser, o, find["how"], find["steps"])
                again = any((h["kind"], h["what"]) == (find["kind"], find["what"]) for h in hits)
                print(("AGAIN " if again else "gone  ") + f"{find['kind']}: {find['what']}  {find['how']}")
                for a in find["steps"]:
                    print("   ", say(a))
                new += again
        else:
            for seed in range(o.seed, o.seed + o.runs):
                how = how_of(seed, o)
                hits, done = one(browser, o, how, seed=seed, seconds=o.seconds)
                print(f"{seed}: {len(done)} steps, {len(hits)} finds  {how}", flush=True)
                for h in hits:
                    f = out / (re.sub(r"\W+", "-", f"{h['kind']}-{h['what']}")[:90].strip("-") + ".json")
                    known = f.exists()
                    if not known:
                        find = {**h, "seed": seed, "how": how, "steps": done[:h["step"] + 1]}
                        if o.cut:
                            find["steps"] = cut(browser, o, find) or find["steps"]
                        f.write_text(json.dumps(find, ensure_ascii=False, indent=1), encoding="utf-8")
                        new += 1
                    print(f"  {'     ' if known else 'NEW  '}{h['kind']}: {h['what']}  (step {h['step']})", flush=True)
        print("Been in:", ", ".join(sorted(getattr(one, "seen", ()))))
        if getattr(one, "files", None):
            print("Files:", ", ".join(f"{x} {one.files.count(x)}" for x in sorted(set(one.files))))
        browser.close()
    return 1 if new else 0


if __name__ == "__main__":
    sys.exit(main())
