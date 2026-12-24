"""The K value (flow dynamics) of a spool: chosen on the printer it is remembered, back in the AMS it is set again."""
import contextlib, types
from helper import done
from filament_tool import bambu, kvalues

sent = []


class Printer:
    state = {"status": "connected"}
    tray = []
    job = "idle"
    def snapshot(self):
        return {"print": {}}
    def k_table(self):
        return [{"filament_id": "GFA00", "name": "My K", "cali_idx": 7, "k": 0.03},
                {"filament_id": "GFA00", "name": "Other", "cali_idx": 9, "k": 0.02}]
    def control(self, c, a):
        sent.append((c, a))
        return {"ok": True}


t = Printer()
bambu.one_nozzle = lambda p: True
bambu.signed = lambda p: False
bambu.nozzle_dia = lambda p: "0.4"
bambu.job = lambda s: {"state": t.job}
bambu.ha_trays = lambda s: t.tray
bambu.name_of = lambda p: p
spools = []
remembered = {}


class Conn:
    def execute(self, q, a=()):
        if q.startswith("UPDATE"):
            remembered[a[1]] = a[0]
            return
        return [dict(id=i, ams_slot=s, k_profile=remembered.get(i)) for i, s in spools]


kvalues.db = types.SimpleNamespace(session=lambda: contextlib.nullcontext(Conn()))
row = lambda i: [{"entity": "bambu:0", "name": "S1", "cali_idx": i, "filament_id": "GFA00"}]
go = lambda give=True: (kvalues.look("p2", t, give), kvalues._work.submit(lambda: 0).result())
t.tray = row(-1)
go()
assert not sent  # first look: only noted
spools[:] = [(1, "S1")]
t.tray = row(-1)
go()
assert not sent  # new spool, nothing remembered
kvalues.SETTLE_S = -1
t.tray = row(7)
go()
assert "My K" in remembered[1]  # chosen on the printer: remembered
spools[:] = []
go()
spools[:] = [(1, "S1")]
t.tray = row(-1)
t.job = "running"
go()
assert not sent  # comes in during a print: waits
t.job = "idle"
go(False)
assert not sent  # advanced control off: nothing is sent
spools[:] = []
go()
spools[:] = [(1, "S1")]
go()
assert sent == [("ksel", {"gid": 0, "cali_idx": 7})], sent
go()
assert len(sent) == 1

done()
