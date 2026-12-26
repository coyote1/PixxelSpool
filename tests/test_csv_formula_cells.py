"""CSV for Excel / Numbers: a text that would be a formula stays text, also with a space or an empty line before it; other texts are as they were typed."""
import csv
import io
import zipfile
from datetime import date

from helper import Client, begin, done, ok
from filament_tool import db, main, settings, stats

begin()
c = Client(main.app)
FORMULAS = [w + x for w in ("", " ", "\n", "\r\n", "\t", "\u00a0") for x in ("=1+1", "+1", "-1", "@A1")]
PLAIN = [" Box = blue", "\nsecond line", "a=b", "1-2", " ", "Ünal's", "'x", "", "a\n=b"]
with db.session(write=True) as conn:
    for n, t in enumerate(FORMULAS + PLAIN):
        stats.record_print(conn, f"t{n}", t, "finish", [], 100, "P")
    names = [r[0] or "" for r in conn.execute("SELECT name FROM prints ORDER BY id")]
rows = list(csv.reader(io.StringIO(c.get("/api/export/prints.csv").text.lstrip("\ufeff"), newline=""), delimiter=";" if settings.decimal_sep() == "," else ","))
got = {int(r[0]): r[2] for r in rows[1:]}
risky = [n for n in names if n.strip()[:1] in ("=", "+", "-", "@")]
ok("the texts are there", len(got) == len(names) and len(risky) >= 4, (len(got), names))
ok("none is a formula", all(got[i] == "'" + n for i, n in enumerate(names, 1) if n in risky), [got[i] for i, n in enumerate(names, 1) if n in risky])
ok("the others are unchanged", all(got[i] == n for i, n in enumerate(names, 1) if n not in risky), [(n, got[i]) for i, n in enumerate(names, 1) if n not in risky])

day = date.today().isoformat()
settings.save({"orders": [{"id": "a", "kind": "shop", "shop": " =1+1", "name": "\n@A1", "date": day, "items": [], "subtotal": 1, "total": 1}]})
z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/orders/export/{day[:4]}.zip").content))
text = z.read(f"orders-{day[:4]}.csv").decode()
ok("the table of orders too", "' =1+1" in text and "'\n@A1" in text, text)
done()
