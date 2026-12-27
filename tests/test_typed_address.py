"""An address typed on a phone, for Home Assistant and Spoolman: a space in it does not matter, a wrong one gets a message
that says what is wrong. A long token copied with line breaks works."""
from helper import Client, begin, done, ok

begin()
from filament_tool import homeassistant, spoolman
from filament_tool.main import app

c = Client(app)
asked = []
homeassistant.test_connection = lambda url, token: asked.append((url, token))


def ha(url, token="abc"):
    r = c.put("/api/ha/config", json={"url": url, "token": token})
    return r.status_code, r.json().get("error")


ok("a space after the dot", ha("http://192.168. 1.100 :8123", "eyJh\nbGci ")[0] == 200 and asked[-1] == ("http://192.168.1.100:8123", "eyJhbGci"), asked)
WHERE = (409, "Please enter an address like http://192.168.1.100:8123")
ok("a port that is none", ha("http://192.168.1.100:abc") == WHERE, ha("http://192.168.1.100:abc"))
ok("half an IPv6 address", ha("http://[::1") == WHERE, ha("http://[::1"))
ok("a token that can't be one", ha("http://192.168.1.100:8123", "schlüssel") == (409, "Token rejected by Home Assistant"), ha("http://192.168.1.100:8123", "schlüssel"))

ok("Spoolman: the same", spoolman.normalize_url("192.168. 1.20 :7912") == ["http://192.168.1.20:7912"], spoolman.normalize_url("192.168. 1.20 :7912"))
for bad in ("http://192.168.1.20:abc", "http://[::1", "http://127.0.0.1:99999"):
    r = c.post("/api/spoolman/fetch", json={"url": bad})
    ok(f"Spoolman at {bad}", (r.status_code, r.json()["error"]) == (409, "Invalid address"), r.text)
done()
