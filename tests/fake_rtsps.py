"""A camera as in the X1 and H2 printers for the tests: RTSP over TLS, the pictures as RTP inside the same connection."""
import base64, socket, struct, threading, time
from fractions import Fraction
import av
from fake_printer import _tls

CLOCK = 90000


def nals(codec: str, pix: str = "yuv420p", n: int = 60) -> list:
    """The pictures of a video, each as the list of its packets (without start codes)."""
    enc = av.CodecContext.create(codec, "w")
    enc.width, enc.height, enc.pix_fmt, enc.framerate, enc.gop_size = 320, 240, pix, 30, 10
    enc.time_base = Fraction(1, 30)
    if codec.startswith("libx26"):
        enc.options = {"preset": "ultrafast", "tune": "zerolatency", **({"x265-params": "log-level=none"} if codec == "libx265" else {})}
    out = []
    for i in range(n + 1):
        fr = None
        if i < n:
            fr = av.VideoFrame(320, 240, "rgb24")
            fr.planes[0].update(bytes([i * 4 % 256]) * fr.planes[0].buffer_size)
            fr = fr.reformat(format=pix)
            fr.pts = i
        for p in enc.encode(fr):
            raw = bytes(p)
            out.append([x.rstrip(b"\0") for x in raw.replace(b"\0\0\0\1", b"\0\0\1").split(b"\0\0\1") if x]
                       if codec.startswith("libx26") else [raw])
    return out


class Camera:
    """name: H264, H265 or another codec as the SDP calls it; audio: a second track with AAC."""

    def __init__(self, name: str, pictures: list, audio: bool = False, payload=None):
        self.name, self.pictures, self.audio, self.payload = name, pictures, audio, payload
        self.asked, self.ctx, self.srv = [], _tls(), socket.create_server(("127.0.0.1", 0))
        self.port = self.srv.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            c, _ = self.srv.accept()
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _sdp(self) -> bytes:
        s = f"v=0\r\no=- 0 0 IN IP4 127.0.0.1\r\ns=x\r\nt=0 0\r\nm=video 0 RTP/AVP 96\r\na=rtpmap:96 {self.name}/{CLOCK}\r\n"
        if self.name == "H264":
            sps = [base64.b64encode(n).decode() for n in self.pictures[0] if n[0] & 31 in (7, 8)]
            s += f"a=fmtp:96 packetization-mode=1;sprop-parameter-sets={','.join(sps)}\r\n"
        s += "a=control:track1\r\n"
        if self.audio:
            s += ("m=audio 0 RTP/AVP 97\r\na=rtpmap:97 MPEG4-GENERIC/16000/1\r\na=fmtp:97 streamtype=5;profile-level-id=1;mode=AAC-hbr;"
                  "sizelength=13;indexlength=3;indexdeltalength=3;config=1408\r\na=control:track2\r\n")
        return s.encode()

    def _client(self, c):
        try:
            c = self.ctx.wrap_socket(c, server_side=True)
            f = c.makefile("rb")
            while True:
                first, head = f.readline().decode().split(), {}
                while line := f.readline().decode().strip():
                    k, v = line.split(":", 1)
                    head[k.lower()] = v.strip()
                self.asked.append(first[0])
                more, body = "", b""
                if "authorization" not in head and first[0] != "OPTIONS":
                    c.sendall(f"RTSP/1.0 401 Unauthorized\r\nCSeq: {head['cseq']}\r\nWWW-Authenticate: Basic realm=\"x\"\r\n\r\n".encode())
                    continue
                if first[0] == "OPTIONS":
                    more = "Public: OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN\r\n"
                elif first[0] == "DESCRIBE":
                    body = self._sdp()
                    more = f"Content-Type: application/sdp\r\nContent-Length: {len(body)}\r\n"
                elif first[0] == "SETUP":
                    more = f"Transport: {head['transport']}\r\n"
                c.sendall(f"RTSP/1.0 200 OK\r\nCSeq: {head['cseq']}\r\nSession: 1\r\n{more}\r\n".encode() + body)
                if first[0] == "PLAY":
                    return self._play(c)
        except (OSError, IndexError, ValueError):
            pass

    def _play(self, c):
        seq = [0, 0]

        def rtp(ch: int, pt: int, last: bool, ts: int, data: bytes):
            p = struct.pack(">BBHII", 0x80, pt | (0x80 if last else 0), seq[ch] & 0xFFFF, ts & 0xFFFFFFFF, 7 + ch) + data
            seq[ch] += 1
            c.sendall(b"$" + struct.pack(">BH", ch * 2, len(p)) + p)
        i = 0
        while True:
            ts, pic = i * CLOCK // 30, self.pictures[i % len(self.pictures)]
            for k, n in enumerate(pic):
                last, parts = k == len(pic) - 1, [n[j:j + 1200] for j in range(0, len(n), 1200)]
                if self.payload:
                    for j, d in enumerate(parts):
                        rtp(0, 96, j == len(parts) - 1, ts, self.payload(j * 1200, d))
                elif len(parts) == 1:
                    rtp(0, 96, last, ts, n)
                else:                       # in pieces: FU-A (H.264) or FU (H.265)
                    h = 1 if self.name == "H264" else 2
                    kind = n[0] & 31 if h == 1 else n[0] >> 1 & 63
                    top = bytes([n[0] & 0xE0 | 28]) if h == 1 else bytes([n[0] & 0x81 | 49 << 1, n[1]])
                    parts = [n[j:j + 1200] for j in range(h, len(n), 1200)]
                    for j, d in enumerate(parts):
                        rtp(0, 96, last and j == len(parts) - 1, ts,
                            top + bytes([kind | (0x80 if not j else 0) | (0x40 if j == len(parts) - 1 else 0)]) + d)
            if self.audio:
                aac = b"\x01\x18\x20\x07"
                rtp(1, 97, True, i * 16000 // 30, struct.pack(">HH", 16, len(aac) << 3) + aac)
            i += 1
            time.sleep(1 / 30)
