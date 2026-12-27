"""What the tests share. Import it first: it makes a data folder of its own (never the real one), sets the mock mode and keeps
every connection to the outside shut. Everything a test needs is made in code, there is no printer, reader or network.

plans.py next to it is the same for prints planned on several printers. A test is a plain script: it calls ok() for every check and done() at its end. Without done() it counts as failed.
"""
import atexit
import copy
import errno
import io
import json
import os
import re
import shutil
import socket
import sys
import tempfile
import threading
import time
import types
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = tempfile.mkdtemp(prefix="pixxelspool-test-")
atexit.register(shutil.rmtree, DATA, True)
os.environ.update(PIXXELSPOOL_DATA=DATA, FILAMENT_MOCK="1")
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
os.sync = lambda: None      # it waits for everything else the computer writes

# ------------------------------------------------------------ no network
_connect, _names = socket.socket.connect, socket.getaddrinfo


def _local(host) -> bool:
    return str(host or "localhost") in ("localhost", "::1") or str(host).startswith("127.")


def _only_local(sock, address):
    if sock.family in (socket.AF_INET, socket.AF_INET6) and not _local(address[0]):
        raise OSError(errno.ENETUNREACH, "no network in tests")
    return _connect(sock, address)


def _only_local_names(host, *a, **k):
    if not _local(host):
        raise socket.gaierror(socket.EAI_NONAME, "no network in tests")
    return _names(host, *a, **k)


socket.socket.connect, socket.getaddrinfo = _only_local, _only_local_names

# ------------------------------------------------------------ checks
_checks, _bad = 0, 0


def ok(name: str, good, got="") -> None:
    """One check. got: what there was instead, printed when it fails."""
    global _checks, _bad
    if callable(good):      # it would always be true
        raise TypeError(f"{name}: a function instead of its answer")
    _checks += 1
    if not good:
        _bad += 1
        print(f"FAILED line {sys._getframe(1).f_lineno}: {name}  {got}", flush=True)


def refused(call, *a, **k) -> bool:
    """The call is turned down with a message for the user."""
    from filament_tool.logic import InventoryError
    try:
        call(*a, **k)
    except InventoryError:
        return True
    return False


def done() -> None:
    """The end of a test: an assert that did not hold never gets here."""
    asserts = len(re.findall(r"^\s*assert\b", Path(sys.argv[0]).read_text(encoding="utf-8"), re.M))
    print(f"{_checks + asserts} checks, {_bad} failed", flush=True)      # run.py looks for this line
    # threads of the app still work: one that writes while Python shuts down would end a good test with an error
    atexit._run_exitfuncs()
    sys.stdout.flush()
    os._exit(bool(_bad))


# ------------------------------------------------------------ stand-ins
class Clock:
    """Stands in for the module time inside a module under test: x.time = Clock(). go(60): a minute later."""

    def __init__(self, running: bool = False):
        self.running, self.off, self.start = running, 0.0, (time.time(), time.monotonic())

    def go(self, seconds: float) -> None:
        self.off += seconds

    def time(self) -> float:
        return (time.time() if self.running else self.start[0]) + self.off

    def monotonic(self) -> float:
        return (time.monotonic() if self.running else self.start[1]) + self.off

    def __getattr__(self, name):
        return getattr(time, name)


class _AtOnce:
    def __init__(self, target, args=(), kwargs=None, **_):
        self.run = lambda: target(*args, **(kwargs or {}))

    def start(self) -> None:
        self.run()


AT_ONCE = types.SimpleNamespace(Thread=_AtOnce, Lock=threading.Lock, Timer=threading.Timer)     # x.threading = AT_ONCE


class Answer:
    def __init__(self, status: int, headers: list, body: bytes):
        self.status_code, self.content = status, body
        self.headers = {k.decode().lower(): v.decode() for k, v in headers}
        self.set_cookies = [v.decode() for k, v in headers if k.lower() == b"set-cookie"]
        self.text = body.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.content)


class Client:
    """Calls the app without a server: Client(app).get("/api/x").status_code / .text / .json()"""

    def __init__(self, app, client: str = "127.0.0.1"):
        self.app, self.client, self.cookies = app, client, {}

    def request(self, method: str, path: str, json=None, headers=None, data: bytes = b"") -> Answer:
        import asyncio
        body = _dumps(json).encode() if json is not None else data
        head = {"host": "127.0.0.1:8000", "content-type": "application/json", **(headers or {})}
        if self.cookies:
            head["cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        path, _, query = path.partition("?")
        scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http",
                 "path": path, "raw_path": path.encode(), "query_string": query.encode(), "root_path": "",
                 "headers": [(k.lower().encode(), v.encode()) for k, v in head.items()], "client": (self.client, 5555),
                 "server": ("127.0.0.1", 8000)}
        start, got, asked = {}, [], []

        async def receive():
            if asked:
                await asyncio.sleep(3600)
            asked.append(1)
            return {"type": "http.request", "body": body, "more_body": False}

        async def send(m):
            start.update(m) if m["type"] == "http.response.start" else got.append(m.get("body", b""))
        asyncio.run(self.app(scope, receive, send))
        return Answer(start["status"], start["headers"], b"".join(got))

    def __getattr__(self, name):
        return lambda path, **k: self.request(name.upper(), path, **k)


_dumps = json.dumps


def begin(**settings_) -> None:
    """A fresh database (catalog and storage are in it) and the settings."""
    from filament_tool import db, settings
    db.init()
    settings.save({**settings.load(), "setup_done": True, **settings_})


def print_file(filaments=((1, "PLA", "00AE42", 42),), minutes: int = 60, plate_extra: str = "", files=None) -> io.BytesIO:
    """A small sliced 3MF. filaments: (id, material, RRGGBB, grams)"""
    f = io.BytesIO()
    fils = "".join(f'<filament id="{i}" tray_info_idx="GFA00" type="{m}" color="#{c}" used_g="{g}"/>' for i, m, c, g in filaments)
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("Metadata/slice_info.config", '<config><plate><metadata key="index" value="1"/>'
                   f'<metadata key="prediction" value="{minutes * 60}"/><metadata key="weight" value="{sum(x[3] for x in filaments)}"/>'
                   f"{plate_extra}{fils}</plate></config>")
        for name, text in {"3D/3dmodel.model": "<model></model>", **(files or {})}.items():
            z.writestr(name, text)
    f.seek(0)
    return f


# ------------------------------------------------------------ printers and spools
NO_CHIP = {"tray_uuid": "0" * 32, "tag_uid": "0" * 16}


def mock_printer(pid: str = "p1", raw=None):
    """The only printer there is, connected."""
    from filament_tool import bambu, live
    t = bambu.MockPrinter(pid, lambda *a, **k: None)
    t.state, t.fresh, t._serial = {"status": "connected", "detail": ""}, True, ""
    if raw is not None:
        t.raw = raw
    live.printers.clear()
    live.printers[pid] = t
    return t


def tray(i, uuid=None, material="PLA", color="FF0000FF", remain=100, **k) -> dict:
    """A loaded slot as the printer reports it. uuid: the chip of a Bambu spool"""
    return {"id": str(i), "tray_type": material, "tray_color": color, "tray_info_idx": "GFA00", "remain": remain, "tray_weight": "1000",
            **NO_CHIP, **({"tray_uuid": uuid} if uuid else {}), **k}


def unit(*trays, uid=0, bits="f") -> dict:
    """One AMS as the printer reports it. bits: which slots have something in them, hexadecimal"""
    return {"ams": [{"id": str(uid), "humidity_raw": "30", "temp": "25", "tray": list(trays)}], "tray_exist_bits": bits, "tray_now": "0"}


def printer(pid: str = "t1", weights=None, alone: bool = True):
    """A printer whose reports the test sends with step(). weights: grams per slot of the file it prints"""
    from filament_tool import bambu, live, push, watcher
    from filament_tool.api import machines

    class Printer(bambu.BambuThread):
        def _fetch_weights(self, jb):
            self.state.update(weights=dict(self.file_weights), weights_task=jb["task"], weights_name=jb["name"], weights_fils={})
            self._fetching = False
    push.send = lambda *a, **k: None
    watcher.LATE_WAITS = ()
    p = Printer(pid, machines._bambu_changed)
    p._serial, p.state, p.fresh, p.file_weights = "", {"status": "connected"}, True, weights or {}
    if alone:
        live.printers.clear()
    live.printers[pid] = p
    return p


def watcher():
    """The part that books prints and writes notices, as after a start of the app."""
    from filament_tool import live
    from filament_tool.api import ams
    from filament_tool.watcher import Watcher
    live.watch = Watcher(lambda: dict(live.printers), lambda i: "", lambda: None, lambda i: ams.job_view(i), lambda: None)
    return live.watch


def report(p, **k) -> None:
    from filament_tool import bambu
    with p._lock:
        bambu.merge(p.raw, {"print": copy.deepcopy(k)})
    p._changed()
    time.sleep(.05)


def step(p, w, **k) -> None:
    """The printer reports this, and the watcher looks at it."""
    report(p, **k)
    w._printer(p.pid, p)


def clear() -> None:
    from filament_tool import db
    with db.session(write=True) as c:
        for t in ("prints", "seats", "notices", "events", "usage", "spools"):
            c.execute(f"DELETE FROM {t}")


PLA = "SELECT p.id FROM products p JOIN lines l ON l.id=p.line_id WHERE l.name LIKE 'PLA%' LIMIT 1"


def new_spool(product_id=None, **k) -> int:
    from filament_tool import db
    with db.session(write=True) as c:
        product_id = product_id or c.execute(PLA).fetchone()[0]
        i = c.execute("INSERT INTO spools (product_id,status,weight_g) VALUES (?,'stored',1000)", (product_id,)).lastrowid
        for name, v in k.items():
            c.execute(f"UPDATE spools SET {name}=? WHERE id=?", (v, i))
        return i


def spool(i: int) -> dict:
    from filament_tool import db
    keys = "status,ams_slot,ams_bound,remain_pct,opened_at,weighed,slot_id,needs_return"
    with db.session() as c:
        return dict(c.execute(f"SELECT {keys} FROM spools WHERE id=?", (i,)).fetchone())


def put_in(slot: str, i: int) -> None:
    """Assign a spool to an AMS slot by hand."""
    from filament_tool import amsmatch, db
    from filament_tool.api import ams
    with db.session() as c:
        amsmatch.assign_ams(c, next(t for t in ams.view() if t["name"] == slot), i)


def prints() -> list:
    from filament_tool import db
    with db.session() as c:
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in c.execute("SELECT * FROM prints ORDER BY id")]


def used(p: dict) -> list:
    """Who a print was booked on: [(spool, grams)]"""
    return [(d["spool_id"], d["grams"]) for d in p["detail"]]


def notes() -> list:
    """The notices: [(title, [what goes into it])]"""
    from filament_tool import db
    for x in threading.enumerate():     # a print file that could not be read is said by a thread of its own
        if x.name == "late-print-file":
            x.join(10)
    with db.session() as c:
        return [(r["title"], json.loads(r["args"] or "[]")) for r in c.execute("SELECT title,args FROM notices ORDER BY id")]


class Queue:
    """The print queue with one printer p2 that notes what it is told; one PLA file is in the print archive."""
    NAME = "Flowerpot"

    def __init__(self):
        from filament_tool import archive, bambu, planned, printerfiles, printqueue
        from filament_tool.api import control, queue, signin
        self.planned, self.queue, self.control, self.signin, self._add = planned, queue, control, signin, printqueue.add
        begin(archive=True)
        self.file = archive.keep(print_file(minutes=90).getvalue(), self.NAME + ".gcode.3mf")
        signin.adv_why = lambda: ""
        bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "on": True}
        bambu.model_name, bambu.name_of, bambu.nozzle_sizes = lambda s: "A1", lambda p: "A1", lambda s: [0.4]
        printerfiles.upload_print_file = lambda *a, **k: "/cache/x.gcode.3mf"
        ams = {"id": "0", "info": "1003", "dry_time": 0, "tray": [tray(0, color="00AE42FF")],
               "dry_setting": {"dry_temperature": 0, "dry_duration": 0, "dry_filament": ""}}
        t = self.printer = mock_printer("p2", {"print": {"fun2": "20", "subtask_name": "Before", "ams": {
            "ams": [ams], "tray_exist_bits": "1", "ams_exist_bits": "1"}}})
        self.report, self.ams, self.sent, self.told = t.raw["print"], ams, [], []       # sent: prints, told: commands to the AMS
        self.refuse = self.stuck = False
        t.start_print = lambda *a: self.sent.append(a) or {"ok": True}
        t.control = self._told
        self.reset()

    def _told(self, act, a):
        self.told.append((act, dict(a)))
        if self.refuse:
            return {"ok": False, "reason": "nope"}
        if act == "dry":
            self.ams.update(dry_time=a["hours"] * 60, dry_setting={"dry_temperature": a["temp"], "dry_duration": a["hours"],
                                                                   "dry_filament": a["filament"]})
        if act == "dry_stop" and not self.stuck:
            self.ams["dry_time"] = 0
        return {"ok": True}

    def online(self, on: bool = True) -> None:
        from filament_tool import bambu
        self.printer.state = {"status": "connected", "trays": bambu.ha_trays(self.printer.raw)} if on else {"status": "error"}

    def reset(self) -> None:
        """Nothing planned, nothing sent, the printer has finished print 100."""
        for x in (self.sent, self.told, self.control.start_pending, self.control.sent_entry, self.planned._seen, self.planned._stopped,
                  self.planned._dry_seen, self.planned._sent):
            x.clear()
        self.refuse = self.stuck = False
        self.report.update(gcode_state="FINISH", task_id="100", subtask_id="100")
        self.ams["dry_time"] = 0
        self.ams["tray"][0]["tray_color"] = "00AE42FF"
        self.online()
        self.sql("DELETE FROM queue")
        self.sql("DELETE FROM notices")

    def sql(self, q: str, *a) -> list:
        from filament_tool import db
        with db.session(write=True) as c:
            return [tuple(r) for r in c.execute(q, a)]

    def add(self, copies: int = 1) -> int:
        from filament_tool import db
        with db.session(write=True) as c:
            return self._add(c, self.file, 1, None, copies)

    def change(self, q: int, **k):
        return self.queue.queue_change(q, k)

    def plan(self, q=None, ahead: float = 3600, **k) -> int:
        """Planned in an hour with an empty build plate, unless k says something else."""
        q = q or self.add()
        self.change(q, **{"start_at": self.planned.time.time() + ahead, "on": "p2", "clear": True, **k})
        return q

    def entry(self, q: int):
        return next((e for e in self.queue.view()["entries"] if e["id"] == q), None)

    def due(self, q: int, ago: float = 1) -> None:
        """Its time was so many seconds ago (negative: is still to come)."""
        self.sql("UPDATE queue SET start_at=? WHERE id=?", self.planned.time.time() - ago, q)

    def look(self) -> None:
        """What happens every 15 seconds; waits for a print that is being sent."""
        self.planned.tick()
        for x in threading.enumerate():
            if x.name == "planned-print":
                x.join(10)

    def last(self) -> tuple:
        return (notes() or [("", ["", ""])])[-1]
