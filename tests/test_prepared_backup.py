"""A backup from somebody else with HTML where a color, a day or a number belongs (SQLite takes text there, too): it does not get into the pages, the rest is restored."""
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
slot = dst.execute("SELECT id FROM slots ORDER BY id").fetchone()[0]
dst.execute("UPDATE slots SET row = ? WHERE id = ?", (BAD, slot))
dst.execute("UPDATE spools SET measured_g = ?, is_refill = ? WHERE id = ?", (BAD, BAD.encode(), b))
dst.execute("UPDATE spools SET measured_g = 812 WHERE id = ?", (a,))
for plate in (3, BAD):
    dst.execute("INSERT INTO prints (ts, task, name, state, grams, plate) VALUES ('2026-12-03 10:00:00', ?, 'Part', 'finish', 12.5, ?)", (f"t{plate}", plate))
dst.commit()
dst.close()
z = io.BytesIO()
with zipfile.ZipFile(z, "w") as f:
    f.write(raw, "inventory.db")
    cfg = json.loads(settings.PATH.read_text(encoding="utf-8"))
    cfg["cabinets"] = [{**c, "unit": c["unit"] + BAD} for c in settings.load()["cabinets"]]
    key = cfg["cabinets"][0]["key"]
    cfg["room"] = {"co2": "sensor.co2", "co2_max": BAD, "pm25_max": 30}
    cfg["climate"] = {key: {"hum": "sensor.hum", "max_hum": BAD, "ok_hum": 35}}
    cfg["bulk"] = {"on": True, "per": "all", "tiers": [{"n": BAD, "pct": 5}, {"n": 4, "pct": BAD}, {"n": 6, "pct": 35}], "skip": [], "add": []}
    cfg["orders"] = [{"id": "o1", "date": "2026-12-01", "items": [{"id": i, "name": "Part", "qty": 1, "total": 5} for i in ("u1" + BAD, "u2", 7)]}]
    f.writestr("settings.json", json.dumps(cfg))
up = db.DATA_DIR / "up.zip"
up.write_bytes(z.getvalue())
ok("restored", backups._restore_upload(up, "")["ok"])
with db.session() as c:
    ok("no HTML in the colors", not c.execute("SELECT COUNT(*) FROM products WHERE hex LIKE '%<%'").fetchone()[0])
    ok("a real color stays", c.execute("SELECT hex FROM products WHERE id = ?", (pid,)).fetchone()[0] == hex_)
    ok("nor in the days", tuple(c.execute("SELECT received_at, opened_at, dried_at FROM spools WHERE id = ?", (b,)).fetchone()) == (None, None, None))
    ok("real days stay", tuple(c.execute("SELECT received_at, opened_at FROM spools WHERE id = ?", (a,)).fetchone()) == ("2026-12-01", "2026-12-02 10:11:12"))
    ok("nor in the numbers", tuple(c.execute("SELECT measured_g, is_refill FROM spools WHERE id = ?", (b,)).fetchone()) == (None, 0))
    ok("nor in a slot's row", not c.execute("SELECT COUNT(*) FROM slots WHERE typeof(row) != 'integer'").fetchone()[0])
    ok("real numbers stay", c.execute("SELECT measured_g FROM spools WHERE id = ?", (a,)).fetchone()[0] == 812)
    ok("nor in the prints", [tuple(r) for r in c.execute("SELECT grams, plate FROM prints ORDER BY id")] == [(12.5, 3), (12.5, None)])
ok("nor in the storages", [c["unit"] for c in settings.load()["cabinets"]] == ["rod"] * len(cfg["cabinets"]), settings.load()["cabinets"])
st = settings.load()
ok("nor in the limits of the sensors", (st["room"], st["climate"]) == ({"co2": "sensor.co2", "pm25_max": 30}, {key: {"hum": "sensor.hum", "ok_hum": 35}}), (st["room"], st["climate"]))
ok("nor in the volume discount", st["bulk"]["tiers"] == [{"n": 6, "pct": 35}], st["bulk"])
ok("nor in the lines of an order", [i["id"] for i in st["orders"][0]["items"]] == ["u2", 7], st["orders"])

done()
