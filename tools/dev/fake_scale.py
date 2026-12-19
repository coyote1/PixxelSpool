#!/usr/bin/env python3
"""Play a PixxelScale against a running PixxelSpool: pair it, then say what hangs on it (one command per line).

    python3 tools/dev/fake_scale.py [http://localhost:8135]

    hang 962 [uid]   a spool of 962 g (with its empty spool); with the uid of a spool's tag it is scanned first
    off              take it off
    cell ok|none|range, steady 0|1, calibrated 0|1
    quit             (the scale is removed from PixxelSpool again)

It answers orders like the firmware (zero, calibrate) and says hello as often. Works while no app password is set.
"""
import json
import select
import sys
import time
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
    except OSError:         # PixxelSpool restarts
        return 0, {}


code = call("/api/wreader/code", {})[1]["code"]
me = call("/api/wreader/pair", {"code": code, "fw": "1.0.0-esphome", "hw": "PixxelScale neo (ESP32 DevKitC, HX711)"})[1]
st = {"kind": "scale", "fw": "1.0.0-esphome", "hw": "PixxelScale neo (ESP32 DevKitC, HX711)", "nfc": True, "rssi": -55,
      "cell": "ok", "calibrated": False, "on": False, "grams": 0, "steady": True}
print("paired as", me["name"], flush=True)
fast, last, due = 0.0, 0.0, None
while True:
    if select.select([sys.stdin], [], [], 0.3)[0]:
        cmd = sys.stdin.readline().split()
        if not cmd or cmd[0] == "quit":
            break
        st.pop("uid", None)
        if cmd[0] == "hang":
            st.update(on=st["calibrated"], grams=int(cmd[1]), steady=True)
            if len(cmd) > 2:
                print("scan", call("/api/wreader/scan", {"uid": cmd[2]}, me["token"])[1], flush=True)
                st["uid"], due = cmd[2], {"uid": cmd[2], "grams": int(cmd[1])}
        elif cmd[0] == "off":
            st.update(on=False, grams=0)
        elif cmd[0] == "cell":
            st["cell"] = cmd[1]
        else:
            st[cmd[0]] = cmd[1] == "1"
        last = 0
    if time.time() - last >= (1 if time.time() < fast else 10):
        last = time.time()
        a = call("/api/wreader/hello", st, me["token"])[1]
        if a.get("fast"):
            fast = time.time() + a["fast"]
        o = a.get("scale")
        if o and o["id"] != st.get("ack"):
            print("order", o, flush=True)
            ok = st["steady"] and (o["do"] == "zero" or st["grams"] > 60)
            st.update(ack=o["id"], ack_ok=ok)
            if ok and o["do"] == "calibrate":
                st.update(calibrated=True, grams=o["g"], on=True)
            last = 0
    if due and st["calibrated"]:
        print("weight", call("/api/wreader/weight", due, me["token"])[1], flush=True)
        due = None
call("/api/wreader/" + me["id"], method="DELETE")
