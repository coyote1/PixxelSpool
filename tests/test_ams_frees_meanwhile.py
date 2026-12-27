"""The option "a spool in the AMS frees its slot" is switched off while another device puts a spool away: no two for one slot."""
import sqlite3
from helper import Client, begin, done, new_spool, ok, spool

begin(ams_frees=True)
from filament_tool import db, shelves
from filament_tool.main import app

c = Client(app)
inside, waiting = new_spool(status="in_use", ams_slot="AMS 1 · Slot 1", slot_id=None), new_spool()
propose = shelves.propose_slot


def meanwhile(conn, product_id, *a, **k):
    out = propose(conn, product_id, *a, **k)
    other = sqlite3.connect(db.DB_PATH, timeout=0)      # the other device takes this slot
    try:
        other.execute("UPDATE spools SET slot_id = ?, in_cabinet = 1 WHERE id = ?", (out[0], waiting))
        other.commit()
    except sqlite3.OperationalError:        # has to wait
        pass
    finally:
        other.close()
    return out


shelves.propose_slot = meanwhile
r = c.put("/api/settings", json={"ams_frees": False})
ok("switched", r.status_code == 200, r.text[:200])
ok("the spool in the AMS has a slot again", spool(inside)["slot_id"], spool(inside))
done()
