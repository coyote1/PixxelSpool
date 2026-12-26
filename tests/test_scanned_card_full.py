"""A known spool laid on the reader, with a Bambu tag or a sticker: its card says as much as the one opened in the storage, also when it was used last and
when it has to be dried next."""
from helper import Client, begin, done, new_spool, ok

begin()
from filament_tool.main import app
from filament_tool.api import scans

c, CHIP = Client(app), "AB" * 16
i = new_spool(tray_uid=CHIP, opened_at="2026-01-02", remain_pct=80)
scans.on_tag({"uid": "AABBCC01", "tray_uid": CHIP, "variant_id": "A00-R0", "color_rgba": "C12E1FFF"}, "r1")
got, card = scans.last_scan, c.get(f"/api/spools/{i}").json()
ok("known", got["kind"] == "known" and got["spool"]["id"] == i, got)
ok("nothing missing on the card", set(got["spool"]) == set(card), set(card) - set(got["spool"]))
ok("with its drying clock", (got["spool"].get("dry_clock") or {}).get("limit") == card["dry_clock"]["limit"], got["spool"].get("dry_clock"))
j = new_spool(tray_uid="NFC-04A1B2C3D4E580", opened_at="2026-01-02", remain_pct=50)
scans.on_tag({"plain": True, "uid": "04A1B2C3D4E580", "tray_uid": "NFC-04A1B2C3D4E580"}, "r1")
got, card = scans.last_scan, c.get(f"/api/spools/{j}").json()
ok("the same with a sticker", got["kind"] == "known" and set(got["spool"]) == set(card), set(card) - set(got["spool"]))
done()
