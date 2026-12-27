"""The database is damaged (a dying memory card): the last good backup can still be restored in the app."""
import os
from helper import Client, begin, done, new_spool, ok
from filament_tool import daily_backup, db, main, stats
from filament_tool.api import backups

begin(update_check=False)
for _ in range(20):
    new_spool()
with db.session(write=True) as c:
    c.execute("INSERT INTO prints (ts, name, task, detail) VALUES ('2026-12-01 10:00:00', 'Vase', 't1', '[]')")
name = "backups/" + daily_backup.run(30)
stats.THUMBS.mkdir(parents=True, exist_ok=True)
for i in (1, 7):        # 7: printed after the backup
    (stats.THUMBS / f"p-{i}.png").write_bytes(b"x")
api = Client(main.app)


def damage(*tables) -> None:
    with db.session() as c:
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        size = c.execute("PRAGMA page_size").fetchone()[0]
        pages = [r[0] for r in c.execute(f"SELECT rootpage FROM sqlite_master WHERE name IN ({','.join('?' * len(tables))})", tables)]
    with open(db.DB_PATH, "r+b") as f:
        for p in pages:
            f.seek((p - 1) * size)
            f.write(b"\xff" * size)


def count(table: str) -> int:
    with db.session() as c:
        return c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


ok("a download of a sound one", api.get("/api/backup/download").status_code == 200)
for tables in (("spools",), ("prints",), ("prints_trash", "queue"), ("spools", "prints", "usage", "events", "notices", "passkeys")):
    damage(*tables)
    got = [api.get("/api/backup/download"), api.post("/api/backup/download", json={"password": "secret1"})]
    ok(f"no download that could not be restored: {', '.join(tables)}", [(g.status_code, "damaged" in g.text) for g in got] == [(409, True)] * 2, [g.status_code for g in got])
    r = api.post("/api/backups/restore", json={"name": name})
    ok(f"damaged: {', '.join(tables)}", r.status_code == 200 and count("spools") == 20 and count("prints") == 1, (r.status_code, r.text[:200]))
with db.session() as c:
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
whole = db.DB_PATH.read_bytes()
bad = db.DATA_DIR / "inventory.damaged.db"
for what, blob in (("its first page", b"\xff" * 4096 + whole[4096:]), ("cut off", whole[:len(whole) // 2]), ("empty", b""),
                   ("its table of contents", whole[:100] + b"\xff" * 12 + whole[112:])):
    db.DB_PATH.write_bytes(blob)
    answers = []
    for body in (b"SQLite format 3\0" + b"x" * 5000, None):       # a file that is no backup, then the good one
        try:
            r = api.post("/api/backup/restore", data=body) if body else api.post("/api/backups/restore", json={"name": name})
            answers.append(r.status_code)
        except Exception as e:
            answers.append(repr(e))
        if body:
            ok(f"unreadable, {what}: turned down, nothing changed", answers == [409] and db.DB_PATH.read_bytes() == blob and not bad.exists(), answers)
    ok(f"unreadable, {what}: restored", answers[1:] == [200] and count("spools") == 20 and count("prints") == 1, answers)
    ok(f"unreadable, {what}: the old file is kept", bad.exists() and (bad.read_bytes() == blob or not blob))
    bad.unlink(missing_ok=True)
check, backups._check_restored = backups._check_restored, lambda: 1 / 0
db.DB_PATH.write_bytes(whole[:len(whole) // 2])
ok("a backup that does not work: the old file is back", api.post("/api/backups/restore", json={"name": name}).status_code == 409
   and db.DB_PATH.read_bytes() == whole[:len(whole) // 2] and not bad.exists())
backups._check_restored = check
move, os.replace = os.replace, lambda *a: (_ for _ in ()).throw(PermissionError(13, "in use", str(db.DB_PATH)))
bad.write_bytes(b"from an earlier time")
got = api.post("/api/backups/restore", json={"name": name}).status_code
os.replace = move
ok("it cannot be moved (in use on Windows): nothing is lost", got != 200 and db.DB_PATH.read_bytes() == whole[:len(whole) // 2] and bad.read_bytes() == b"from an earlier time", got)
ok("and the good one after it", api.post("/api/backups/restore", json={"name": name}).status_code == 200 and count("spools") == 20)
ok("the pictures stay", (stats.THUMBS / "p-1.png").exists())
with db.session(write=True) as c:
    new = c.execute("INSERT INTO prints (ts, name, task, detail) VALUES ('2026-12-02 10:00:00', 'Box', 't2', '[]')").lastrowid
ok("the next print does not take the picture of a lost one", new > 7, new)
done()
