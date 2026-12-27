"""Virtual printer: the ten minutes after five wrong access codes stay ten minutes when the clock is set back meanwhile."""
import time as real
import types
from helper import begin, done, ok
from filament_tool import vprinter

begin()
wall, run = [2_000_000_000.0], [5000.0]
vprinter.time = types.SimpleNamespace(time=lambda: wall[0], monotonic=lambda: run[0], strftime=real.strftime, localtime=real.localtime)
said = []
vprinter._event = said.append
for _ in range(vprinter.FAIL_MAX):
    vprinter._login_failed("127.0.0.9", "FTP")
ok("blocked", vprinter._is_blocked("127.0.0.9"))
vprinter._login_blocked("127.0.0.9", "FTP")
ok("until when, by the clock", real.strftime("%H:%M", real.localtime(wall[0] + vprinter.FAIL_BLOCK)) in said[-1], said)
wall[0] -= 5 * 3600
run[0] += vprinter.FAIL_BLOCK - 5
ok("still blocked", vprinter._is_blocked("127.0.0.9"))
run[0] += 10
ok("over after ten minutes", not vprinter._is_blocked("127.0.0.9"))
done()
