"""A pixel clock with AWTRIX NG that restarts between two questions: what it showed comes back, its corner lights too."""
from helper import begin, done, ok
from filament_tool import clock_ng, clocks, wireless_reader

begin()
there: dict = {}        # what the clock has: path -> body
sent = []


def call(r, method, path, body=None):
    if method != "GET":
        sent.append(path)
        there.pop(path, None) if method == "DELETE" else there.update({path: body})
    return {"version": "1.3", "display": {"width": 32, "height": 8}}


clock_ng.call = call
clock_ng.time = type("T", (), {"monotonic": staticmethod(lambda: now), "time": staticmethod(lambda: 0.0)})
now, st, light = 1000.0, {}, "/api/v1/indicators/2"
r = wireless_reader.entry(wireless_reader.add_display("Clock", host="clock.test", via="ng")["id"])
real, lights = clocks.answer, [False, True, False]
clocks.answer = lambda x: {**real(x), "lights": lights}

clock_ng._sync(r, st)
ok("needs you: its light is on", light in there, there)
there.clear()           # restarted
sent.clear()
now += 5
clock_ng._sync(r, st)
ok("not sent again and again", not sent, sent)
now += clock_ng.PRINT_S
clock_ng._sync(r, st)
ok("a minute later it is on again", light in there, there)
lights = [False] * 3
clock_ng._sync(r, st)
ok("off", light not in there, there)
sent.clear()
now += clock_ng.PRINT_S
clock_ng._sync(r, st)
ok("nothing on: nothing to repeat", not [p for p in sent if "indicators" in p], sent)

done()
