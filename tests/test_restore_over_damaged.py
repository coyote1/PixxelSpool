"""The database is damaged (a dying memory card): the last good backup can still be restored in the app."""
from helper import Client, begin, done, new_spool, ok
from filament_tool import daily_backup, db, main, stats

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


for tables in (("spools",), ("prints",), ("prints_trash", "queue"), ("spools", "prints", "usage", "events", "notices", "passkeys")):
    damage(*tables)
    r = api.post("/api/backups/restore", json={"name": name})
    ok(f"damaged: {', '.join(tables)}", r.status_code == 200 and count("spools") == 20 and count("prints") == 1, (r.status_code, r.text[:200]))
ok("the pictures stay", (stats.THUMBS / "p-1.png").exists())
with db.session(write=True) as c:
    new = c.execute("INSERT INTO prints (ts, name, task, detail) VALUES ('2026-12-02 10:00:00', 'Box', 't2', '[]')").lastrowid
ok("the next print does not take the picture of a lost one", new > 7, new)
done()
