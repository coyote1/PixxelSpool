"""What waits holds up nobody: the name of a button from Home Assistant, the settings of a slot while it prints, an entry of the queue."""
import threading, time
from helper import done, ok
from plans import add, control, fresh, machine, printqueue, queue
from filament_tool import habuttons


def button():
    free = []
    habuttons._renew = lambda: None
    habuttons.start = lambda: None
    def name(dev):
        got = habuttons._lock.acquire(timeout=1)
        free.append(got)
        if got:
            habuttons._lock.release()
        free.append("p2" in habuttons.public()["learning"])
        return "Button"
    habuttons._device_name = name
    habuttons.learn("p2")
    ev = {"event_type": "zha_event", "data": {"device_id": "d1", "command": "toggle"}}
    habuttons.handle(ev)
    ok("name asked without the lock, still learning", free == [True, True], free)
    ok("name kept", habuttons.load() and habuttons.load()[0].get("name") == "Button" and not habuttons.public()["learning"],
       habuttons.load())
    got = []
    habuttons.on_press = lambda pid, b: got.append(pid)
    habuttons._last.clear()
    habuttons.handle(ev)
    time.sleep(.2)
    habuttons.handle(ev)
    time.sleep(.2)
    ok("then it presses, once", got == ["p2"], got)


def threads():
    fresh()
    t = machine(gcode_state="RUNNING")
    n = threading.active_count()
    tr = {"entity": "bambu:0", "name": "AMS 1 · Slot 1", "printer": "p2"}
    gate = threading.Event()
    set0 = control._slot_setting
    control._slot_setting = lambda c, x: {"tray_type": "PLA"}
    class Clock:
        time = staticmethod(time.time)
        @staticmethod
        def sleep(s):
            gate.wait(20)
    control.time = Clock
    try:
        for _ in range(5):
            control.send_slot(tr)
        control.send_slot({**tr, "entity": "bambu:1"})
        time.sleep(.2)
        ok("one waits per slot", threading.active_count() - n == 2, threading.active_count() - n)
        t.raw["print"]["gcode_state"] = "FINISH"
        gate.set()
        time.sleep(.5)
        ok("sent once each", sorted(c[1]["gid"] for c in t.cmd) == [0, 1], t.cmd)
        control.send_slot(tr)
        time.sleep(.3)
        ok("later again", len(t.cmd) == 3, t.cmd)
    finally:
        control.time = time
        control._slot_setting = set0


def nested():
    fresh()
    machine()
    q = add()
    q2 = add()
    ch = printqueue.change
    def change(conn, *a):  # the 90 seconds are over just within the open session
        r = ch(conn, *a)
        control.sent_entry["p2"] = dict(conn.execute("SELECT * FROM queue WHERE id=?", (q2,)).fetchone())
        control.start_pending["p2"] = {"at": time.time() - 100, "state": "finish", "task": "100"}
        return r
    printqueue.change = change
    s = time.time()
    try:
        ok("no second write inside the first", queue.queue_change(q, {"start_at": time.time() + 3600, "on": "p2", "clear": True})
           and time.time() - s < 5)
    finally:
        printqueue.change = ch


for f in (button, threads, nested):
    f()

done()
