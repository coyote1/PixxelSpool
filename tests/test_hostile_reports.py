"""Something that is no Bambu printer answers at its address (or a broken one): what it says must not end the connection thread,
take the card of the printer away or fill the memory. Over MQTT and FTP with TLS, see fake_printer.py."""
import json, socket, threading, time
from helper import begin, done, ok
from printer_reports import a1, h2c
from fake_printer import _tls, connect, until
from filament_tool import bambu, printerfiles
from filament_tool.api import machines
from filament_tool.web import to_json

begin()


def raw(f, body: bytes) -> None:
    topic = f"device/{f.serial}/report".encode()
    body = len(topic).to_bytes(2, "big") + topic + body
    for c in list(f.conns):
        c.sendall(b"\x30" + _size(len(body)) + body)


def _size(n: int) -> bytes:
    out = b""
    while True:
        n, x = n >> 7, n & 127
        out += bytes([x | (128 if n else 0)])
        if not n:
            return out


f, t = connect("039TESTA", a1())
hears = lambda n: (f.say(layer_num=n), until(lambda: (t.raw.get("print") or {}).get("layer_num") == n, 3))[1]
ok("it is heard", hears(11))
raw(f, b'{"print":' * 200000 + b"1" + b"}" * 200000)
ok("a report nested without an end: the next one is heard", hears(12))
was, bambu.REPORT_MAX = bambu.REPORT_MAX, 5000
raw(f, b'{"print": {"layer_num": 99, "x": "' + b"x" * 6000 + b'"}}')
time.sleep(.3)
ok("a report far too large is not taken", t.raw["print"]["layer_num"] == 12 and hears(13), t.raw["print"]["layer_num"])
bambu.REPORT_MAX = was

# ever new fields, in the report itself and deep in it: what is kept stays small, and a real report is heard again afterwards
full = h2c()
full["ams"]["ams"] = [{**full["ams"]["ams"][0], "id": str(i)} for i in (0, 1, 2, 3, *range(128, 136))]
full.update(s_obj=list(range(1000)), hms=[{"attr": i, "code": i} for i in range(50)])
f, t = connect("31BTESTA", full)
size = lambda: len(json.dumps(t.raw))
hears(5)
ok("12 AMS, 1000 objects: far below the limit, nothing is missing", size() * 50 < bambu.REPORT_MAX and len(t.raw["print"]["ams"]["ams"]) == 12
   and len(t.raw["print"]["s_obj"]) == 1000 and len(t.raw["print"]["device"]["nozzle"]["info"]) == 7, size())
most = 0
for i in range(40):
    new = {f"k{i}_{n}": "x" * 100 for n in range(1000)}
    raw(f, json.dumps({"print": new if i % 2 else {"device": {"nozzle": new}}}).encode())
    hears(100 + i)
    most = max(most, size())
ok("ever new fields: what is kept stays small", most < 3_000_000, most)
f.send({"print": {"command": "push_status", "msg": 0, **f.report}})
ok("and the printer is heard again", until(lambda: len((t.raw.get("print") or {}).get("ams", {}).get("ams", [])) == 12, 3) and t.fresh, t.fresh)
long = bambu.reply_of({"print": {"command": "x", "sequence_id": "1", "result": "fail", "reason": "y" * 100000}})
ok("a reason without an end is cut", len(long[2]) == 300, len(long[2]))

for body in ('{"nozzle_temper": NaN}', '{"mc_percent": Infinity}', '{"mc_remaining_time": 1e400}', '{"cooling_fan_speed": "nan"}', '{"bed_temper": 1e400}',
             '{"layer_num": NaN, "total_layer_num": -Infinity}', '{"ams": {"ams": [{"id": "0", "temp": "nan", "humidity_raw": "inf", "tray": [{"id": "0", "remain": NaN}]}]}}'):
    f, t = connect("039TESTB", a1())
    raw(f, b'{"print": ' + body.encode() + b"}")
    heard = hears(21)
    try:
        said = to_json([machines._printer_card("p1", t), t.state]) and ""
    except (ValueError, OverflowError) as e:
        said = repr(e)
    ok(f"no number: {body}", heard and not said, said)

# a list of files that never ends
srv, sent = socket.create_server(("127.0.0.1", 0)), []


def ftp() -> None:
    try:
        serve()
    except OSError:         # PixxelSpool has hung up
        pass


def serve() -> None:
    ctx, data = _tls(), None
    c = ctx.wrap_socket(srv.accept()[0], server_side=True)
    say = lambda s: c.sendall(s.encode() + b"\r\n")
    say("220 hello")
    for line in c.makefile("r"):
        cmd = line.split()[0]
        if cmd == "PASV":
            data = socket.create_server(("127.0.0.1", 0))
            p = data.getsockname()[1]
            say(f"227 ok (127,0,0,1,{p >> 8},{p & 255})")
        elif cmd == "NLST":
            say("150 list")
            try:
                d = ctx.wrap_socket(data.accept()[0], server_side=True)
                for _ in range(400):
                    d.sendall((b"x" * 90 + b".3mf\r\n") * 100)
                    sent.append(1)
                d.close()
            except OSError:
                pass
            say("226 done")
        else:
            say("230 ok" if cmd in ("USER", "PASS") else "200 ok")


threading.Thread(target=ftp, daemon=True).start()
there, printerfiles.LIST_MAX = printerfiles._ImplicitFTP.connect, 200_000
printerfiles._ImplicitFTP.connect = lambda self, host, port: there(self, host, srv.getsockname()[1])
try:
    said = str(len(printerfiles.list_print_files({"ip": "127.0.0.1", "code": "12345678"})))
except ValueError as e:
    said = str(e)
ok("a list of files without an end is broken off", said == "Print file too large", (said, len(sent)))
done()
