"""The lock after wrong passwords lasts as long as it says, also when the clock of the device is set back meanwhile (it was
ahead until it got the time from the network)."""
import types
from helper import begin, done, ok
from filament_tool import auth

begin()
auth.set_password("secret1")
wall, run = [2_000_000_000.0], [5000.0]      # the clock on the wall, and the time since the start
auth.time = types.SimpleNamespace(time=lambda: wall[0], monotonic=lambda: run[0], strftime=lambda *a: "")


def tries(password: str) -> str:
    try:
        return "in" if auth.check_password(password, "phone") else "wrong"
    except auth.Locked as e:
        return str(e)


ok("five wrong ones", [tries(str(i)) for i in range(5)] == ["wrong"] * 5)
ok("locked for 30 s", tries("secret1").endswith("again in 30 s."), tries("secret1"))
wall[0] -= 5 * 3600      # set back by five hours
ok("still 30 s", tries("secret1").endswith("again in 30 s."), tries("secret1"))
run[0] += 31
wall[0] += 31
ok("then in", tries("secret1") == "in", tries("secret1"))
ok("wrong ones before are forgotten", tries("x") == "wrong" and tries("secret1") == "in")
wall[0] += 86400         # set forward: no way around the lock
[tries(str(i)) for i in range(5)]
wall[0] += 86400
ok("set forward: locked all the same", "again in" in tries("secret1"), tries("secret1"))
done()
