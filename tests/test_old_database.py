"""Data of the first public version (1.0): everything is still there after the start, a second start changes nothing, and
several threads asking for the print queue at the same moment do not get into each other's way."""
import json
import sqlite3
import threading
from pathlib import Path
from helper import DATA, Client, done, ok
from filament_tool import db, main, printqueue, settings

OLD = """
CREATE TABLE lines (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, complete INTEGER NOT NULL DEFAULT 0, zone TEXT, brand TEXT,
  spool_g INTEGER, net_g INTEGER, price REAL, dry_temp INTEGER, dry_hours REAL, shop_url TEXT);
CREATE TABLE products (id INTEGER PRIMARY KEY, line_id INTEGER NOT NULL REFERENCES lines(id), color_name TEXT NOT NULL, bambu_no TEXT UNIQUE,
  hex TEXT, swatch INTEGER NOT NULL DEFAULT 0, name_en TEXT, name_de TEXT, variant_id TEXT, material_id TEXT, colors TEXT, kind TEXT,
  in_catalog INTEGER NOT NULL DEFAULT 0, sku TEXT);
CREATE TABLE tag_map (variant_id TEXT PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id));
CREATE TABLE slots (id TEXT PRIMARY KEY, kind TEXT NOT NULL CHECK (kind IN ('cabinet', 'overflow')), cabinet TEXT NOT NULL,
  row INTEGER NOT NULL, pos INTEGER NOT NULL);
CREATE TABLE spools (id INTEGER PRIMARY KEY, product_id INTEGER NOT NULL REFERENCES products(id), tray_uid TEXT UNIQUE, tag_uid TEXT,
  is_refill INTEGER NOT NULL DEFAULT 0, weight_g INTEGER, production TEXT,
  status TEXT NOT NULL DEFAULT 'stored' CHECK (status IN ('stored', 'in_use', 'empty')), slot_id TEXT REFERENCES slots(id),
  in_cabinet INTEGER NOT NULL DEFAULT 0, note TEXT, created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')), received_at TEXT, opened_at TEXT, ams_slot TEXT, remain_pct INTEGER,
  needs_return INTEGER NOT NULL DEFAULT 0, dried_at TEXT, tag_json TEXT, price REAL, measured_g INTEGER, measured_at TEXT, printer_id TEXT,
  manual_place INTEGER NOT NULL DEFAULT 0, refill_ask INTEGER NOT NULL DEFAULT 0, ams_bound INTEGER NOT NULL DEFAULT 0, ams_prev TEXT);
CREATE UNIQUE INDEX one_per_product ON spools(product_id) WHERE in_cabinet = 1;
CREATE UNIQUE INDEX one_per_slot ON spools(slot_id) WHERE in_cabinet = 1;
CREATE TABLE usage (id INTEGER PRIMARY KEY, ts TEXT NOT NULL DEFAULT (datetime('now', 'localtime')), spool_id INTEGER NOT NULL REFERENCES spools(id),
  remain_pct INTEGER NOT NULL);
CREATE TABLE notices (id INTEGER PRIMARY KEY, ts TEXT NOT NULL DEFAULT (datetime('now', 'localtime')), kind TEXT NOT NULL, key TEXT NOT NULL UNIQUE,
  level TEXT NOT NULL DEFAULT 'info', title TEXT NOT NULL, args TEXT NOT NULL DEFAULT '[]', link TEXT NOT NULL DEFAULT '',
  read INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0);
CREATE TABLE prints (id INTEGER PRIMARY KEY, ts TEXT NOT NULL DEFAULT (datetime('now', 'localtime')), task TEXT NOT NULL UNIQUE, name TEXT, state TEXT,
  grams REAL, cost REAL, detail TEXT NOT NULL DEFAULT '[]', printer TEXT);
CREATE TABLE events (id INTEGER PRIMARY KEY, ts TEXT NOT NULL DEFAULT (datetime('now', 'localtime')), spool_id INTEGER REFERENCES spools(id),
  action TEXT NOT NULL, detail TEXT);
CREATE TABLE queue (id INTEGER PRIMARY KEY AUTOINCREMENT, pos REAL NOT NULL, sha TEXT NOT NULL, plate INTEGER NOT NULL DEFAULT 1, printer TEXT,
  copies INTEGER NOT NULL DEFAULT 1, done INTEGER NOT NULL DEFAULT 0, prefer TEXT NOT NULL DEFAULT '{}', added TEXT NOT NULL DEFAULT (datetime('now', 'localtime')));
INSERT INTO lines (id, name, price) VALUES (1, 'PLA Basic', 25.99), (2, 'My Line', 12.5);
INSERT INTO products (id, line_id, color_name, hex) VALUES (1, 2, 'Moss', '#335533'), (2, 2, 'Sand', '#CCBB99');
INSERT INTO slots VALUES ('K-1-1', 'cabinet', 'L', 1, 1), ('K-1-2', 'cabinet', 'L', 1, 2), ('Ü-K1', 'overflow', 'L', 0, 1);
INSERT INTO spools (id, product_id, status, slot_id, in_cabinet, remain_pct, price, note) VALUES (1, 1, 'stored', 'K-1-1', 1, 45, 15, 'first'),
  (2, 2, 'in_use', 'K-1-2', 1, 80, 16, NULL), (3, 2, 'stored', 'Ü-K1', 0, 100, NULL, NULL), (4, 1, 'empty', NULL, 0, 0, NULL, NULL);
INSERT INTO usage (spool_id, remain_pct) VALUES (1, 100), (1, 45);
INSERT INTO prints (task, name, state, grams, cost, detail) VALUES ('t1', 'Lamp', 'finish', 35, 0.55, '[{"slot": "A1", "spool_id": 1, "grams": 35, "cost": 0.55}]');
INSERT INTO queue (pos, sha) VALUES (1, 'aa');
"""
SETTINGS = {"cabinets": [{"key": "L", "code": "K", "name": "Cellar", "label": "", "unit": "level", "rows": 2, "per_row": 3, "numbering": "num",
                          "shelves": 1, "dry": False, "lower_from": 0}],
            "low_remain_pct": 12, "backup_keep_days": 60, "setup_done": True, "update_check": False, "min_stock": {"1": 2},
            "shop_list": [{"id": 1, "since": "2025-01-01 10:00:00"}]}


def state() -> dict:
    with db.session() as c:
        rows = lambda q: [tuple(r) for r in c.execute(q)]
        return {"spools": rows("SELECT id, product_id, status, slot_id, in_cabinet, remain_pct, price, note FROM spools ORDER BY id"),
                "usage": rows("SELECT spool_id, remain_pct FROM usage ORDER BY id"), "prints": rows("SELECT task, name, state, grams, cost FROM prints"),
                "colors": rows("SELECT id, color_name, hex FROM products WHERE line_id = 2"), "queue": rows("SELECT sha, copies FROM queue")}


def start():
    db.before_version("9.9.9")
    db.init()
    settings.note_version("9.9.9")


c = sqlite3.connect(db.DB_PATH)
c.executescript(OLD)
c.close()
settings.PATH.write_text(json.dumps(SETTINGS))
before = state()
start()
after, s = state(), settings.load()
ok("everything still there", before == after, (before, after))
ok("the settings as well", (s["low_remain_pct"], s["backup_keep_days"], s["min_stock"], s["cabinets"][0]["name"]) == (12, 60, {"1": 2}, "Cellar"), s)
ok("its reserve is an entry of its own", [(r["cab"], r["areas"]) for r in s["reserves"]] == [("L", 1)] and not s["cabinets"][0].get("shelves"), s["reserves"])
with db.session() as c:
    ok("the queue is complete right after the start", {"start_at", "clear", "dry_h", "dry_st", "seen"} <= {r[1] for r in c.execute("PRAGMA table_info(queue)")})
api = Client(main.app)
for p in ("/api/overview", "/api/settings", "/api/stats", "/api/queue", "/api/prints", "/api/spools/1", "/"):
    r = api.get(p)
    ok(f"{p} answers", r.status_code == 200, (r.status_code, r.text[:200]))


def dump():
    with db.session() as c:
        return list(c.iterdump()), settings.PATH.read_text(), sorted(p.name for p in (Path(DATA) / "backups").iterdir())


was = dump()
start()
ok("a second start changes nothing", dump() == was)

wrong = []
for n in range(10):
    with db.session(write=True) as c:
        c.execute("DROP TABLE queue")
        c.execute("CREATE TABLE queue (id INTEGER PRIMARY KEY AUTOINCREMENT, pos REAL NOT NULL, sha TEXT NOT NULL)")
    b = threading.Barrier(6)

    def ask():
        try:
            with db.session() as c:
                b.wait()
                printqueue.ensure(c)
        except Exception as e:
            wrong.append(repr(e))
    ts = [threading.Thread(target=ask) for _ in range(6)]
    [t.start() for t in ts]
    [t.join() for t in ts]
ok("the queue asked for by several threads at once", not wrong, wrong[:2])


class Slow:         # the column came from another thread just after this one looked
    def execute(self, q):
        if q.startswith("ALTER"):
            raise sqlite3.OperationalError("duplicate column name: seen")
        return []


printqueue.ensure(Slow())
ok("a column another thread was faster with is no error", True)

done()
