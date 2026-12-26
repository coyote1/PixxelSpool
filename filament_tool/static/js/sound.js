// Sounds
// ------------------------------------------------------------ one instrument, one key, one room
// Every sound comes from the same instrument: a felt mallet on a warm glass bar, in D major, in the same small room. So
// they belong together, and yet each one is told apart by its melody alone:
//   ok     read: a fifth up, quick and light            weigh  the weight is taken: one soft chime
//   place  a spool is in its place: low, clicks in      done   a print is finished: a chord that opens
//   note   something new: one note, twice, calm         err    not possible: two muffled low notes, no buzzing
// They are worked out here (no files to load) and played as <audio>, so an iPhone plays them with the mute switch on too.
const SOUNDS = {
  ok: { len: 1.15, room: 0.2, loud: -13, notes: [{ f: 587.33, t: 0, ring: 0.5, a: 0.8 }, { f: 880, t: 0.078, ring: 0.95 }] },
  weigh: { len: 1.35, room: 0.3, loud: -16, notes: [{ f: 739.99, t: 0, ring: 1.05, soft: 0.012, a: 0.7 }, { f: 1174.66, t: 0.012, ring: 1.15, soft: 0.014, a: 0.55 }] },
  place: { len: 0.95, room: 0.16, loud: -13, notes: [{ f: 293.66, t: 0, ring: 0.26, tap: 1.6 }, { f: 440, t: 0.062, ring: 0.62, a: 0.9 }] },
  done: { len: 2.3, room: 0.34, loud: -13.5, notes: [{ f: 293.66, t: 0, ring: 1.5, soft: 0.02, a: 0.4 }, { f: 587.33, t: 0, ring: 1, a: 0.75 }, { f: 739.99, t: 0.1, ring: 1.05, a: 0.75 },
    { f: 880, t: 0.2, ring: 1.15, a: 0.8 }, { f: 1174.66, t: 0.33, ring: 1.7, a: 0.85 }] },
  note: { len: 1.3, room: 0.26, loud: -15, notes: [{ f: 659.26, t: 0, ring: 0.6 }, { f: 659.26, t: 0.165, ring: 1, a: 0.7 }] },
  err: { len: 0.75, room: 0.1, loud: -13.5, notes: [{ f: 349.23, t: 0, ring: 0.2, dark: 1 }, { f: 277.18, t: 0.125, ring: 0.34, dark: 1 }] },
};
// what sounds along with a note: how high, how loud, how long it lasts (against the note itself)
const TONE = [[1, 1, 1], [0.5, 0.14, 0.7], [2, 0.3, 0.55], [3, 0.1, 0.38], [4.19, 0.075, 0.2], [5.43, 0.035, 0.13], [6.79, 0.02, 0.09]];
function makeSound({ len, room, loud, notes }, tone = TONE) {
  const rate = 44100, n = Math.ceil(rate * len), out = [new Float32Array(n), new Float32Array(n)];
  let seed = 7; const noise = () => { seed = (seed * 16807) % 2147483647; return seed / 1073741823.5 - 1; };
  for (const { f, t, ring, a = 1, soft = 0.004, tap = 1, dark = 0 } of notes) {
    const s0 = Math.round(t * rate), at = Math.round(soft * rate);
    for (const [k, vol, lasts] of tone) {
      if (f * k > 9000) continue;
      const amp = a * vol * (dark ? Math.pow(0.62, k - 1) * (k === 2 ? 1.6 : 1) : 1), fall = Math.exp(-6.9 / (ring * lasts * rate));
      for (let c = 0; c < 2; c++) {      // a hair apart left and right: it opens to the sides
        const w = 2 * Math.PI * f * k * (1 + (c ? 1 : -1) * 0.00045) / rate, g = 2 * Math.cos(w), b = out[c], end = Math.min(n - s0, Math.ceil(ring * lasts * rate * 1.35));
        let y1 = Math.sin(-w + c * 0.35 * (k - 1)), y2 = Math.sin(-2 * w + c * 0.35 * (k - 1)), env = amp;
        for (let i = 0; i < end; i++) {
          const y = g * y1 - y2; y2 = y1; y1 = y;
          b[s0 + i] += y * env * (i < at ? 0.5 - 0.5 * Math.cos(Math.PI * i / at) : 1); env *= fall;
        }
      }
    }
    // the felt touching the bar
    let lp = 0, hp = 0; const cut = dark ? 0.08 : 0.2;
    for (let i = 0; i < rate * 0.03 && s0 + i < n; i++) {
      lp += (noise() - lp) * cut; hp += (lp - hp) * 0.06; const v = (lp - hp) * a * tap * 0.16 * Math.min(1, i / 30) * Math.exp(-i / (rate * 0.0045)); out[0][s0 + i] += v; out[1][s0 + i] += v;
    }
  }
  // the room: four echoes that feed each other, duller with every round
  const taps = [1031, 1327, 1523, 1871].map((d) => ({ b: new Float32Array(d), i: 0, lp: 0 })), pre = Math.round(0.011 * rate);
  const dry = [out[0].slice(), out[1].slice()];
  for (let i = 0; i < n; i++) {
    const inL = i >= pre ? dry[0][i - pre] : 0, inR = i >= pre ? dry[1][i - pre] : 0, r = taps.map((x) => (x.lp += (x.b[x.i] - x.lp) * 0.42)), half = (r[0] + r[1] + r[2] + r[3]) / 2;
    taps.forEach((x, j) => { x.b[x.i] = (j % 2 ? inR : inL) * 0.5 + (r[j] - half) * 0.8; x.i = (x.i + 1) % x.b.length; });
    out[0][i] += (r[0] + r[2] * 0.7 - r[3] * 0.4) * room * 2; out[1][i] += (r[1] + r[3] * 0.7 - r[2] * 0.4) * room * 2;
  }
  // as loud as its place among the others: measured where it is loudest (100 ms), with a soft ceiling
  const win = Math.round(rate * 0.1); let sum = 0, top = 0;
  for (let i = 0; i < n; i++) { sum += out[0][i] ** 2 + out[1][i] ** 2; if (i >= win) sum -= out[0][i - win] ** 2 + out[1][i - win] ** 2; if (sum > top) top = sum; }
  const gain = Math.pow(10, loud / 20) / (Math.sqrt(top / win / 2) || 1), fade = Math.round(rate * 0.06), lim = (v) => (Math.abs(v) < 0.6 ? v : Math.sign(v) * (0.6 + 0.35 * Math.tanh((Math.abs(v) - 0.6) / 0.35)));
  const data = new DataView(new ArrayBuffer(44 + n * 4)), str = (o, t) => [...t].forEach((c, i) => data.setUint8(o + i, c.charCodeAt(0)));
  str(0, "RIFF"); data.setUint32(4, 36 + n * 4, true); str(8, "WAVEfmt "); data.setUint32(16, 16, true); data.setUint16(20, 1, true); data.setUint16(22, 2, true);
  data.setUint32(24, rate, true); data.setUint32(28, rate * 4, true); data.setUint16(32, 4, true); data.setUint16(34, 16, true); str(36, "data"); data.setUint32(40, n * 4, true);
  for (let i = 0; i < n; i++) for (let c = 0; c < 2; c++) data.setInt16(44 + i * 4 + c * 2, Math.round(lim(out[c][i] * gain * Math.min(1, (n - i) / fade)) * 32767), true);
  return data.buffer;
}
const sounds = {};
const SILENCE = "data:audio/wav;base64,UklGRsQAAABXQVZFZm10IBAAAAABAAEAQB8AAEAfAAABAAgAZGF0YaAAAACA" + "gICA".repeat(53);      // 20 ms of nothing
function soundOf(name) {
  if (sounds[name]) return sounds[name];
  const a = sounds[name] = new Audio(SILENCE); a._url = URL.createObjectURL(new Blob([makeSound(SOUNDS[name])], { type: "audio/wav" }));
  a.preload = "auto"; a.setAttribute("playsinline", ""); return a;
}
const voiced = (a) => { if (!a._on) { a._on = true; a.src = a._url; } return a; };      // from now on it has its sound
// worked out while nothing else is going on, one after the other
(function ready(names) { if (names.length) (window.requestIdleCallback || ((f) => setTimeout(f, 300)))(() => { soundOf(names[0]); ready(names.slice(1)); }, { timeout: 8000 }); })(Object.keys(SOUNDS));
try { if (navigator.audioSession) navigator.audioSession.type = "playback"; } catch (e) {}
let audioUnlocked = false;
// iOS only allows sound after a touch, each player on its own. They play silence for it and get their sound afterwards: played
// muted, the sounds came through now and then (the refusal of one touch took the mute off while the next one already played)
function unlockAudio() {
  if (audioUnlocked) return;
  audioUnlocked = true;
  for (const a of Object.keys(SOUNDS).map(soundOf)) if (!a._on) a.play().then(() => voiced(a), () => { if (!a._on) audioUnlocked = false; });
}
["pointerdown", "touchend", "click", "keydown"].forEach((ev) => document.addEventListener(ev, unlockAudio, { passive: true }));
// what: a name from SOUNDS, or true / false for "ok" / "err"
function beep(what, force = false) {
  if (!force && pref("sound", "on") !== "on") return Promise.resolve();
  const a = voiced(soundOf(SOUNDS[what] ? what : what ? "ok" : "err"));
  // p.catch: nobody touched the page yet, then there is no sound, and no error in the console either
  try { a.pause(); a.currentTime = 0; a.volume = 1; const p = a.play(); p?.catch((e) => { if (e.name === "NotAllowedError") { a._on = false; a.src = SILENCE; } }); return p; } catch (e) { return Promise.reject(e); }
}
