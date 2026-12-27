"""Planned prints on printers that are made anew for every case: what happens when the connection, PixxelSpool or a person gets in
between. (helper.Queue is the shorter one: one printer that stays.)"""
import threading
import time

import helper
from filament_tool import archive, bambu, db, live, planned, printerfiles, printqueue
from filament_tool.api import control, printfiles, queue, signin

helper.begin(archive=True)
FILE = archive.keep(helper.print_file(minutes=90).getvalue(), "Flowerpot.gcode.3mf")
signin.adv_why, signin.adv_allowed, signin.adv_check = lambda: "", lambda: True, lambda: None
bambu.get = lambda pid: {"id": pid, "ip": "192.0.2.1", "serial": "", "on": True}
bambu.model_name, bambu.name_of, bambu.nozzle_sizes = lambda s: "A1", lambda p: "A1", lambda s: [0.4]


class Printer(bambu.MockPrinter):
    """sent: the prints it was given, cmd: the other commands"""

    def __init__(self, pid):
        super().__init__(pid, lambda *a, **k: None)
        self.sent, self.cmd = [], []

    def start_print(self, *a):
        self.sent.append(a)
        return {"ok": True, "reason": ""}

    def control(self, act, a):
        self.cmd.append((act, dict(a)))
        return {"ok": True, "reason": ""}


def tray(i="0", material="PLA") -> dict:
    return helper.tray(i, material=material, color="00AE42FF", remain=80)


def machine(pid: str = "p2", ams=None, kind=Printer, **k):
    """A connected printer that has finished print 100. k: what else it reports"""
    t = kind(pid)
    t.raw = {"print": {"fun2": "20", "gcode_state": "FINISH", "task_id": "100", "subtask_id": "100", "subtask_name": "Before", "ams": ams or {
        "ams": [{"id": "0", "info": "1003", "dry_time": 0, "dry_setting": {"dry_temperature": 0}, "tray": [tray()]}],
        "tray_exist_bits": "1", "ams_exist_bits": "1"}, **k}}
    t.state, t.fresh = {"status": "connected", "trays": bambu.ha_trays(t.raw), "ams_known": True}, True
    live.printers[pid] = t
    return t


def upload(*a, **k) -> str:
    return "/cache/x.gcode.3mf"


def fresh() -> None:
    """No printer, nothing in the queue, nothing remembered."""
    for x in (live.printers, control.start_pending, control.sent_entry, printfiles.reprinting, planned._sent, planned._seen, planned._dry_seen,
              planned._stopped):
        x.clear()
    printerfiles.upload_print_file = upload
    with db.session(write=True) as c:
        printqueue.ensure(c)
        for t in ("queue", "notices", "queue_try"):
            c.execute(f"DELETE FROM {t}")


def add(copies: int = 1) -> int:
    with db.session(write=True) as c:
        return printqueue.add(c, FILE, 1, None, copies)


def at(q: int, seconds: float) -> None:
    with db.session(write=True) as c:
        c.execute("UPDATE queue SET start_at=? WHERE id=?", (time.time() + seconds, q))


def plan(pid: str = "p2", copies: int = 1, now: bool = True, **k) -> int:
    """A planned print. now: its time has come"""
    q = add(copies)
    queue.queue_change(q, {"start_at": time.time() + 3600, "on": pid, "clear": True, **k})
    if now:
        at(q, -1)
    return q


def wait() -> None:
    for x in threading.enumerate():
        if x.name in ("planned-print", "planned-dry-stop"):
            x.join(15)


def go() -> None:
    planned.tick()
    wait()


def row(q: int):
    with db.session() as c:
        r = c.execute("SELECT * FROM queue WHERE id=?", (q,)).fetchone()
        return dict(r) if r else None


def notes() -> list:
    return helper.notes()


def why() -> str:
    """Why the last planned print did not start"""
    n = [a[1] for t, a in notes() if t.startswith("Planned print not started")]
    return n[-1] if n else ""


def by_hand(q) -> None:
    slots = {str(f["id"]): 0 for f in archive.meta(FILE)["plates"][0]["filaments"]}
    printfiles.archive_print(FILE, {"printer": "p2", "plate": 1, "slots": slots, "queue": q})
