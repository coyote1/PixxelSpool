"""Web Push against a push service made up here: the phone can read what arrives and the signature is right, a phone that is gone
(404, 410) is dropped and one in trouble (500) stays, signing in again makes no second device. The page tells by the id whether
the server still knows this browser: the switch "On this device" stayed on after the device was removed."""
import hashlib
import http.server
import json
import os
import re
import struct
import threading

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from helper import ROOT, begin, done, ok

begin()
from filament_tool import push        # noqa: E402

got, answer = [], {}


class Phone:
    def __init__(self, name: str):
        self.name, self.key, self.auth = name, ec.generate_private_key(ec.SECP256R1()), os.urandom(16)
        self.pub = push._raw_pub(self.key)

    def sub(self) -> dict:
        return {"endpoint": f"https://127.0.0.1/{self.name}", "keys": {"p256dh": push._b64(self.pub), "auth": push._b64(self.auth)}}

    def read(self, data: bytes) -> dict:
        """RFC 8291 with the HKDF of the library, not the app's own."""
        salt, (size, n) = data[:16], struct.unpack("!IB", data[16:21])
        theirs = data[21:21 + n]
        shared = self.key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), theirs))
        ikm = HKDF(hashes.SHA256(), 32, self.auth, b"WebPush: info\0" + self.pub + theirs).derive(shared)
        key, nonce = (HKDF(hashes.SHA256(), k, salt, b"Content-Encoding: " + t + b"\0").derive(ikm) for k, t in ((16, b"aes128gcm"), (12, b"nonce")))
        plain = AESGCM(key).decrypt(nonce, data[21 + n:], None)
        assert plain.endswith(b"\2") and len(data) <= size
        return json.loads(plain[:-1])


class Service(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        got.append((self.path[1:], self.headers, self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(answer.get(self.path[1:], 201))
        self.send_header("Content-Length", "0")
        self.end_headers()


srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Service)
threading.Thread(target=srv.serve_forever, daemon=True).start()
real = push._send_one
push._send_one = lambda s, *a: real({**s, "endpoint": s["endpoint"].replace("https://127.0.0.1", f"http://127.0.0.1:{srv.server_port}")}, *a)
phones = {n: Phone(n) for n in "abc"}
for p in phones.values():
    push.subscribe(p.sub(), p.name)
push.subscribe(phones["a"].sub(), "a again")
names = lambda: sorted(d["name"] for d in push.devices())
ok("signed in again: still one device", names() == ["a again", "b", "c"], names())

r = push.send("Fertig ✅", "Benchy für €", "/#go=print%3A5", "print:5")
ok("each phone gets it once and can read it", sorted(n for n, *_ in got) == ["a", "b", "c"] and r["sent"] == 3
   and all(phones[n].read(data) == {"title": "Fertig ✅", "body": "Benchy für €", "url": "/#go=print%3A5", "tag": "print:5"} for n, _, data in got), r)
head = got[0][1]
token, key = re.fullmatch(r"vapid t=([^,]+), k=(\S+)", head["Authorization"]).groups()
signed, _, sig = token.rpartition(".")
sig, claims = push._unb64(sig), json.loads(push._unb64(signed.split(".")[1]))
ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), push._unb64(key)).verify(     # raises if it is wrong
    encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big")), signed.encode(), ec.ECDSA(hashes.SHA256()))
ok("signed for this service, with the key the page gets", key == push.public_key() and claims["aud"] == f"http://127.0.0.1:{srv.server_port}"
   and head["TTL"] == "86400" and head["Content-Encoding"] == "aes128gcm", (claims, dict(head)))

answer.update(a=410, b=404, c=500)
r = push.send("x")
ok("gone ones are dropped, one in trouble stays", (r["removed"], r["failed"], names()) == (2, 1, ["c"]) and push.devices()[0]["error"] == "HTTP 500", (r, push.devices()))
answer.clear()
push.send("x")
ok("back again: no error, no second message for the others", push.devices()[0]["error"] == "" and [n for n, *_ in got].count("a") == 2, [n for n, *_ in got])

js = (ROOT / "filament_tool" / "static" / "js" / "push.js").read_text(encoding="utf-8")
known = js[js.index("async function pushKnown"):js.index("async function loadPush")]
ok("the page looks for the id the server gives", push.devices()[0]["id"] == hashlib.sha1(phones["c"].sub()["endpoint"].encode()).hexdigest()[:12]
   and '"SHA-1"' in known and "slice(0, 12)" in known)
ok("and so knows whether this device is still signed in", "await pushKnown(sub)" in js[js.index("async function loadPush"):js.index("async function loadPushHa")]
   and "!await pushKnown(sub)" in js[js.index("async function pushEnable"):js.index("async function pushDisable")])
done()
