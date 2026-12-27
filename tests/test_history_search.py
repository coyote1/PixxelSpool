"""The search in Jobs › Prints: a file from a Mac can hold its "ü" in two parts (u and the two dots), typed it is one."""
import unicodedata
from helper import begin, done, ok
from filament_tool import db, stats

begin(update_check=False)
apart = unicodedata.normalize("NFD", "Schlüssel für Zoë")
with db.session() as conn:
    for name in (apart, "Schlüssel 2", "Schlussel 3", "Würfel"):
        conn.execute("INSERT INTO prints (task, name, detail) VALUES (?, ?, '[]')", (name, name))
found = lambda q: sorted(unicodedata.normalize("NFC", p["name"]) for p in stats.history(conn, q=q)["prints"])
with db.session() as conn:
    ok("typed in one piece", found("schlüssel") == ["Schlüssel 2", "Schlüssel für Zoë"], found("schlüssel"))
    ok("typed in two parts", found(unicodedata.normalize("NFD", "schlüssel")) == ["Schlüssel 2", "Schlüssel für Zoë"])
    ok("several words, capitals", found("ZOË FÜR") == ["Schlüssel für Zoë"], found("ZOË FÜR"))
    ok("nothing typed: all of them", len(found("")) == 4)
    ok("another name", found("würfel") == ["Würfel"])
done()
