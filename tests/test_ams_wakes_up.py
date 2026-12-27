"""A printer that was just switched on, or PixxelSpool just started: the AMS units report one after the other. Spools assigned by
hand keep their slot until the full picture is there."""
import json
import sqlite3
import threading
import time
import types

from helper import begin, clear, done, new_spool, ok, printer, put_in, report, spool, tray, unit
from filament_tool import bambu, db, live

begin(auto_assign=False)
CB = {}


class Client:
    def __init__(self, message, con, dis):
        self.message, self.con = message, con
        CB["c"] = self

    def loop_start(self):
        self.con(self, None, None, 0)

    def __getattr__(self, name):
        return lambda *a, **k: None


bambu._client = lambda serial, code, m, con=None, dis=None: Client(m, con, dis)
bambu._seen_save = lambda *a: None
FULL = {"command": "push_status", "gcode_state": "IDLE", "vt_tray": tray(254, material="", color="00000000"),
        "ams": {**unit(tray(0), tray(1, color="00FF00FF"), tray(2, uuid="A" * 32)), "ams_exist_bits": "1"}}


def session(p):
    p._stop = False
    threading.Thread(target=lambda: p._session({"ip": "192.0.2.1", "serial": "X", "code": "x"}), daemon=True).start()
    time.sleep(.3)


def stop(p):
    p._stop = True
    time.sleep(1.3)


def say(d):
    CB["c"].message(None, None, types.SimpleNamespace(payload=json.dumps({"print": d}).encode()))
    time.sleep(.1)


def slots():
    return [spool(i)["ams_slot"] for i in ids]


def start():
    global ids
    clear()
    p = printer("t1")
    p._mqtt = None
    ids = new_spool(), new_spool(), new_spool(tray_uid="A" * 32)
    session(p)
    say(FULL)
    put_in("AMS 1 · Slot 1", ids[0])
    put_in("AMS 1 · Slot 2", ids[1])
    say(FULL)
    ok("all three are in", slots() == ALL, slots())
    return p


ALL = [f"AMS 1 · Slot {n}" for n in (1, 2, 3)]
p = start()
stop(p)
session(p)
say({"command": "push_status", "gcode_state": "IDLE", "vt_tray": tray(254, material="", color="00000000"),
     "ams": {"ams": [], "ams_exist_bits": "0", "tray_exist_bits": "0"}})
ok("switched on, no AMS yet", slots() == ALL, slots())
say(FULL)
ok("the AMS is back", slots() == ALL, slots())
say({**FULL, "ams": {**FULL["ams"], "tray_exist_bits": "6"}})
ok("one spool taken out goes at once", slots() == [None] + ALL[1:], slots())
stop(p)

p = start()
stop(p)
session(p)
say({"command": "push_status", "gcode_state": "IDLE", "ams": {**unit(tray(0), uid=1), "ams_exist_bits": "2", "tray_exist_bits": "10"}})
ok("only the second AMS is up", slots() == ALL, slots())
stop(p)

p = start()
stop(p)
live.printers.clear()       # PixxelSpool started again: nothing is known yet
p = printer("t1")
p.fresh = False
session(p)
say({"command": "push_status", "ams": {"ams": [{"id": "0", "tray": [{"id": "2", "remain": 99}]}]}})
ok("one slot before the full report", slots() == ALL, slots())
say(FULL)
ok("the full report", slots() == ALL, slots())
stop(p)

# the database is locked while a spool is taken out: made up for with the next report
clear()
p, i = printer("t1"), new_spool()
report(p, gcode_state="IDLE", ams=unit(tray(0), bits="1"))
put_in("AMS 1 · Slot 1", i)
real = sqlite3.connect
lock = real(str(db.DB_PATH), isolation_level=None, check_same_thread=False)
lock.execute("BEGIN IMMEDIATE")
sqlite3.connect = lambda *a, **k: real(*a, **{**k, "timeout": .2})
report(p, gcode_state="IDLE", ams=unit(tray(0), bits="0"))
lock.execute("COMMIT")
lock.close()
ok("locked: still there", spool(i)["ams_slot"] == "AMS 1 · Slot 1", spool(i)["ams_slot"])
report(p, gcode_state="IDLE", ams=unit(tray(0), bits="0"))
ok("the same report again", spool(i)["ams_slot"] is None, spool(i)["ams_slot"])
done()
