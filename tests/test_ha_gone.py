"""Home Assistant is gone for longer: its last values do not count for ever. No humidity notice every morning from a reading of
last week, a pixel clock shows its own sensor again and does not learn from an old value; a short restart changes nothing."""
import threading
import time
from helper import begin, done, ok
from filament_tool import clocks, db, homeassistant, live, settings, watcher

begin()
db.init()
sensor = lambda e, kind, v, unit: {"entity_id": e, "state": str(v), "attributes": {"device_class": kind, "unit_of_measurement": unit}}
STATES = [sensor("sensor.h", "humidity", 61, "%"), sensor("sensor.t", "temperature", 21, "°C"), {"entity_id": "switch.p1", "state": "on", "attributes": {}}]
settings.save({"ha_on": True, "climate": {"L": {"temp": "sensor.t", "hum": "sensor.h", "max_hum": 50}},
               "room": {"temp": "sensor.t", "hum": "sensor.h"}, "plugs": {"p1": "switch.p1"}})
away = [False]


def states(cfg):
    if away[0]:
        raise OSError("connection refused")
    return STATES


homeassistant.load_config, homeassistant.fetch_states = lambda: {"url": "http://127.0.0.1:9", "token": "x"}, states
clock, real, polled, go = [1000.0], time.monotonic, threading.Semaphore(0), threading.Semaphore(0)
homeassistant.time = type("T", (), {"monotonic": staticmethod(lambda: clock[0]), "time": staticmethod(time.time)})
told = []
ha = live.ha = homeassistant.HAThread(lambda m: told.append(m))
ha._wake = type("W", (), {"clear": lambda s: None, "set": lambda s: None, "wait": lambda s, t: (polled.release(), go.acquire())})()
ha.start()


def poll(later: float = 0):
    clock[0] += later
    go.release()
    polled.acquire(timeout=10)
    return ha.state


polled.acquire(timeout=10)
ok("there: values", (ha.state["status"], ha.state["climate"]["L"]["hum"], ha.state["room"]["temp"], ha.state["plugs"]["p1"]["state"]) == ("connected", 61.0, 21.0, "on"), ha.state)
away[0], n = True, len(told)
st = poll(60)
ok("a restart of a minute: the values stay", st["status"] == "error" and st["climate"] and st["room"] and st["plugs"]["p1"]["state"] == "on", st)
n = len(told)
st = poll(3600)
ok("an hour: they are over", (st["climate"], st["room"]) == ({}, {}), (st["climate"], st["room"]))
ok("the plug is not known any more", st["plugs"]["p1"]["state"] == "unavailable", st["plugs"])
ok("the pages are told", len(told) > n)
w = watcher.Watcher.__new__(watcher.Watcher)
w.get_ha = lambda: ha
ok("no notice from an old value", not w._climate())
r = {"id": "c1", "kind": "clock", "via": "ng", "clock": {"temp_off": -6.0}}
clocks.heard(r, {"temp": 24.0, "hum": 40})
ok("the clock shows its own sensor", clocks.climate(r).get("temp") == 18.0 and clocks.climate(r)["from"]["temp"] == "clock", clocks.climate(r))
away[0] = False
st = poll(30)
ok("back: all as before", st["status"] == "connected" and st["climate"]["L"]["hum"] == 61.0 and st["plugs"]["p1"]["state"] == "on", st)

done()
