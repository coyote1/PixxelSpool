"""Firmware update of a wireless reader over Wi-Fi: ordered, not yet published, and a newer one than this PixxelSpool knows."""
from helper import Clock, begin, done, ok
from filament_tool import wireless_reader as wr

begin()
clock = wr.time = Clock()
pub = {}
wr._published_version = lambda manifest: pub.get(manifest)
A, B, C = "0.0.1-esphome", wr.FW_LATEST, "99.0.0-esphome"
OLD = "0.5.6-esphome"


def reader(hw="ESP32 DevKitC (ESPHome)", fw=OLD):
    return wr.entry(wr.pair(wr.new_code()["code"], "", fw, hw)["id"])


def order(r):
    try:
        wr.request_update(r["id"])
        return "ordered"
    except ValueError as e:
        return str(e)


def says(r, fw):
    return wr.hello(wr.entry(r["id"]), {"fw": fw, "nfc": True})


def shown(r):
    x = next(x for x in wr.listing()["readers"] if x["id"] == r["id"])
    return x["update_phase"], x["update_result"]


for name, published, then in (("the one it knows", B, B), ("a newer one", C, C), ("no internet", None, B)):
    r = reader()
    pub["manifest.json"] = published
    ok(f"{name}: ordered", order(r) == "ordered", order(r))
    ok(f"{name}: handed out once", says(r, OLD).get("update") == wr.FW_BASE and "update" not in says(r, OLD) and shown(r)[0] == "installing", shown(r))
    clock.go(40)
    says(r, then)
    ok(f"{name}: arrived", shown(r) == (None, "ok"), shown(r))
r = reader()
pub["manifest.json"] = A
ok("still the old one there", "still being published" in order(r) and "update" not in says(r, OLD))
pub["manifest.json"] = B
order(r)
says(r, OLD)
clock.go(40)
says(r, OLD)
ok("came back with the old one", shown(r) == (None, "failed"), shown(r))
s = reader("PixxelScale neo (ESP32 DevKitC, HX711)", "0.9.3-esphome")
pub["manifest-scale.json"] = "0.9.3-esphome"
ok("the scale has a version of its own", "still being published" in order(s))
pub["manifest-scale.json"] = wr.FW_SCALE
ok("and gets it", order(s) == "ordered" and says(s, "0.9.3-esphome").get("update") == wr.FW_BASE)
done()
