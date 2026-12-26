"""A backup from somebody else with HTML where a color or a day belongs: it does not get into the pages, the rest is restored."""
import io, json, sqlite3, zipfile
from helper import begin, done, new_spool, ok
from filament_tool import db, settings
from filament_tool.api import backups

begin()
a, b = new_spool(received_at="2026-12-01"), new_spool()
BAD = '"><img src=x onerror=alert(1)>'
raw = db.DATA_DIR / "prepared.db"
src, dst = db.connect(), sqlite3.connect(raw)
src.backup(dst)
src.close()
pid, hex_ = dst.execute("SELECT id, hex FROM products WHERE hex IS NOT NULL ORDER BY id").fetchone()
dst.execute("UPDATE products SET hex = hex || ? WHERE id != ?", (BAD, pid))
dst.execute("UPDATE spools SET received_at = '2026-12-01' || ?, opened_at = ?, dried_at = ? WHERE id = ?", (BAD, BAD, BAD, b))
dst.execute("UPDATE spools SET received_at = '2026-12-01', opened_at = '2026-12-02 10:11:12' WHERE id = ?", (a,))
dst.commit()
dst.close()
z = io.BytesIO()
with zipfile.ZipFile(z, "w") as f:
    f.write(raw, "inventory.db")
    cfg = json.loads(settings.PATH.read_text(encoding="utf-8"))
    cfg["cabinets"] = [{**c, "unit": c["unit"] + BAD} for c in settings.load()["cabinets"]]
    f.writestr("settings.json", json.dumps(cfg))
up = db.DATA_DIR / "up.zip"
up.write_bytes(z.getvalue())
ok("restored", backups._restore_upload(up, "")["ok"])
with db.session() as c:
    ok("no HTML in the colors", not c.execute("SELECT COUNT(*) FROM products WHERE hex LIKE '%<%'").fetchone()[0])
    ok("a real color stays", c.execute("SELECT hex FROM products WHERE id = ?", (pid,)).fetchone()[0] == hex_)
    ok("nor in the days", tuple(c.execute("SELECT received_at, opened_at, dried_at FROM spools WHERE id = ?", (b,)).fetchone()) == (None, None, None))
    ok("real days stay", tuple(c.execute("SELECT received_at, opened_at FROM spools WHERE id = ?", (a,)).fetchone()) == ("2026-12-01", "2026-12-02 10:11:12"))
ok("nor in the storages", [c["unit"] for c in settings.load()["cabinets"]] == ["rod"] * len(cfg["cabinets"]), settings.load()["cabinets"])

done()
