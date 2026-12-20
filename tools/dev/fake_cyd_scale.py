#!/usr/bin/env python3
"""Play the CYD wireless scale (firmware/esphome-scale) against a running PixxelSpool with mock data (tools/dev/mock.sh): pair, page through the
spools, find one by id and by tag, weigh it.

    python3 tools/dev/fake_cyd_scale.py [http://localhost:8135]

Gets a pairing code from the server itself (works while no app password is set), so no ESP32 is needed.
"""
import json
import sys
import urllib.error
import urllib.request

URL = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8135").rstrip("/")


def call(path, body=None, token=None, method=None):
    req = urllib.request.Request(URL + path, data=None if body is None else json.dumps(body).encode(),
                                 method=method or ("POST" if body is not None else "GET"))
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


fails = []


def check(ok, what):
    if not ok:
        fails.append(what)


st, code = call("/api/wreader/code", {})
st, p = call("/api/wreader/pair", {"code": code["code"], "name": "Test scale", "fw": "0.1.0-scale", "hw": "cyd"})
check(st == 200, f"pair failed: {st} {p}")
tok, rid = p["token"], p["id"]

# without a token: no spools
st, _ = call("/api/wreader/spools")
check(st == 401, f"spools without token: {st}")
st, _ = call("/api/wreader/weigh", {"spool_id": 1, "gross_g": 900}, "wrong-token")
check(st == 401, f"weigh with a wrong token: {st}")

# paging
st, pg = call("/api/wreader/spools?per=6", token=tok)
print("page 1", st, json.dumps(pg)[:400])
check(st == 200 and pg["page"] == 1 and len(pg["spools"]) <= 6, "first page")
if not pg["total"]:
    sys.exit("No spools on this server: store a few first (mock data starts empty)")
check(all(len(s["hex"]) == 6 and "#" not in s["hex"] for s in pg["spools"]), "hex not RRGGBB")
st, last = call(f"/api/wreader/spools?per=6&page=999", token=tok)
check(last["page"] == last["pages"], "page past the end does not give the last page")
seen = set()
for n in range(1, pg["pages"] + 1):
    seen |= {s["id"] for s in call(f"/api/wreader/spools?per=6&page={n}&sort=id", token=tok)[1]["spools"]}
check(len(seen) == pg["total"], f"paging by id misses spools: {len(seen)} of {pg['total']}")
if pg["materials"]:
    m = pg["materials"][0]
    st, fl = call(f"/api/wreader/spools?material={m}", token=tok)
    check(all(s["material"] == m for s in fl["spools"]), "material filter")

# find by id, unknown id, unknown sticker
sp = pg["spools"][0]
st, f = call("/api/wreader/lookup", {"id": sp["id"]}, tok)
check(f.get("spool", {}).get("id") == sp["id"], "find by id")
st, f = call("/api/wreader/lookup", {"id": 999999}, tok)
check(st == 200 and f["spool"] is None, "unknown id")
st, f = call("/api/wreader/lookup", {"uid": "04A1B2C3D4E5F7"}, tok)
check(st == 200 and f["spool"] is None, f"unknown sticker: {st} {f}")
st, f = call("/api/wreader/lookup", {"uid": "04A1B2C3D4E5F6"}, tok)      # FIXTURE: a spool with this sticker, if any
print("sticker 04A1B2C3D4E5F6 ->", (f.get("spool") or {}).get("id"))
st, f = call("/api/wreader/lookup", {"uid": "zz"}, tok)
check(st == 400, "broken uid accepted")

# weigh: 400 g filament left on the spool
gross = sp["tare_g"] + 400
st, w = call("/api/wreader/weigh", {"spool_id": sp["id"], "gross_g": gross}, tok)
print("weigh", st, w)
check(st == 200 and w["rest_g"] == 400, "weigh: rest")
check(w["spool"]["rest_g"] == 400, "weigh: spool shows exact grams")
st, f = call("/api/wreader/lookup", {"id": sp["id"]}, tok)
check(f["spool"]["rest_g"] == 400, "weight not stored")
st, w = call("/api/wreader/weigh", {"spool_id": sp["id"], "gross_g": max(0, sp["tare_g"] - 50)}, tok)
check(st == 409 and "error" in w, f"less than the tare accepted: {st}")
st, w = call("/api/wreader/weigh", {"spool_id": 999999, "gross_g": 900}, tok)
check(st == 409, f"weigh unknown spool: {st}")
st, w = call("/api/wreader/weigh", {"spool_id": sp["id"], "gross_g": "abc"}, tok)
check(st == 409, f"weigh nonsense: {st}")

call(f"/api/wreader/{rid}", method="DELETE")
st, _ = call("/api/wreader/spools", token=tok)
check(st == 401, "removed scale still accepted")
print("\n".join(fails) or "OK")
sys.exit(1 if fails else 0)
