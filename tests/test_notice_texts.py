"""Entries of the bell from an older version keep their translation after their English text was put differently."""
import json

from helper import ROOT, done, ok

from filament_tool import db, notices

db.init()
old, new = next(iter(db.NOTICE_TEXTS.items()))
with db.session() as conn:
    conn.execute("INSERT INTO notices (kind, key, level, title, args, link) VALUES ('job', 'job:1', 'warn', ?, '[\"PLA\", \"A1\", \"S-1-1\"]', '')", (old,))
db.init()
got = notices.listing()["items"][0]["title"]
ok("the old text is the new one after the update", got == new, got)
for lang in ("de", "es", "fr", "nl"):
    words = json.loads((ROOT / "filament_tool" / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
    missing = [t for t in db.NOTICE_TEXTS.values() if t not in words]
    ok(f"{lang}: every one of them is translated", not missing, missing)
done()
