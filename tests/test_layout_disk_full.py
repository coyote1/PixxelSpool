"""The disk gets full with the last step of a new layout: storages and slots both stay as they were."""
import sqlite3
from helper import Client, begin, done, ok

begin()
from filament_tool import db, settings
from filament_tool.main import app

c, real = Client(app), db.connect


class Full(sqlite3.Connection):
    def commit(self):
        if self.in_transaction:
            raise sqlite3.OperationalError("database or disk is full")


def slots():
    with db.session() as conn:
        return conn.execute("SELECT COUNT(*) FROM slots WHERE kind = 'cabinet'").fetchone()[0]


def connect(path=None):
    conn = sqlite3.connect(str(path or db.DB_PATH), factory=Full)
    conn.row_factory = sqlite3.Row
    return conn


cabs, before = db.cabinets(), slots()
bigger = {"cabinets": [{**cabs[0], "rows": cabs[0]["rows"] + 2}, *cabs[1:]]}
db.connect = connect
r = c.post("/api/layout", json=bigger)
db.connect = real
ok("says so", (r.status_code, r.json().get("error")) == (507, db.FULL), r.text[:200])
ok("the slots are the old ones", slots() == before)
ok("the storages too", db.cabinets() == cabs, (db.cabinets(), cabs))
r = c.post("/api/layout", json=bigger)
ok("with room again it works", r.json().get("ok") and slots() > before and settings.load()["cabinets"][0]["rows"] == cabs[0]["rows"] + 2, r.text[:200])
done()
