"""A button at a printer still works after the server's clock was set back; a press that comes twice counts once."""
import time
from helper import Clock, begin, done, ok
from filament_tool import habuttons


class Wall(Clock):
    back = 0

    def time(self):
        return super().time() - self.back


begin()
clock = habuttons.time = Wall()
habuttons._save([{"printer": "p1", "kind": "event", "event_type": "zha_event", "device": "d1", "command": "on", "sub": ""}])
pressed = []
habuttons.on_press = lambda pid, b: pressed.append(pid)
EVENT = {"event_type": "zha_event", "data": {"device_id": "d1", "command": "on"}}


def press():
    habuttons.handle(EVENT)
    time.sleep(.05)
    return len(pressed)


ok("pressed", press() == 1)
clock.go(2)
ok("the same press again", press() == 1)
clock.go(60)
clock.back = 3600
ok("an hour earlier: a new press", press() == 2, pressed)
ok("the same press again", press() == 2)
done()
