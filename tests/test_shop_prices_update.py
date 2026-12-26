"""The standard prices of an older version are brought up to date once. A power cut in the middle of the first start does not
leave the old ones for good, and a backup of an older version has the new ones right away, not only after the next start."""
import io, json, sqlite3, zipfile
from helper import begin, done, ok
from filament_tool import brands, db, settings
from filament_tool.api import backups

begin()
OLD, NEW = brands.OLD_SHOP_PRICES["2026-11"]["PLA Basic"], brands.SHOP_PRICES["PLA Basic"]


def price(name="PLA Basic"):
    with db.session() as c:
        return c.execute("SELECT price FROM lines WHERE name = ? AND brand IS NULL", (name,)).fetchone()[0]


def as_before():
    """The prices as an installation of November has them, one of them typed by the user."""
    with db.session() as c:
        c.executemany("UPDATE lines SET price = ? WHERE name = ? AND brand IS NULL", [(p, n) for n, p in brands.OLD_SHOP_PRICES["2026-11"].items()])
        c.execute("UPDATE lines SET price = 17.5 WHERE name = 'PLA Matte' AND brand IS NULL")
        c.execute("UPDATE lines SET price = NULL WHERE name = 'PLA Tough+' AND brand IS NULL")
    settings.save({"shop_prices": "2026-11"})


class PowerCut(Exception):
    pass


as_before()
try:
    with db.session() as conn:
        brands.fill_shop_prices(conn)
        raise PowerCut
except PowerCut:
    pass
ok("cut off: the old prices are still there", price() == OLD, price())
ok("and it is not noted as done", settings.load()["shop_prices"] == "2026-11", settings.load()["shop_prices"])
with db.session() as conn:
    brands.fill_shop_prices(conn)
ok("the next start brings the new ones", price() == NEW and price("PLA Tough+") == brands.SHOP_PRICES["PLA Tough+"], price())
ok("a price of the user stays", price("PLA Matte") == 17.5)
ok("noted now", settings.load()["shop_prices"] == brands.SHOP_PRICES_AS_OF)

as_before()
raw = db.DATA_DIR / "raw.db"
src, dst = db.connect(), sqlite3.connect(raw)
src.backup(dst)
src.close(), dst.close()
z = io.BytesIO()
with zipfile.ZipFile(z, "w") as f:
    f.write(raw, "inventory.db")
    f.writestr("settings.json", json.dumps(json.loads(settings.PATH.read_text(encoding="utf-8"))))
with db.session() as conn:
    brands.fill_shop_prices(conn)
up = db.DATA_DIR / "up.zip"
up.write_bytes(z.getvalue())
ok("restored", backups._restore_upload(up, "")["ok"])
ok("a backup of an older version: the new prices at once", price() == NEW and price("PLA Tough+") == brands.SHOP_PRICES["PLA Tough+"], price())
ok("a price of the user stays there too", price("PLA Matte") == 17.5)

done()
