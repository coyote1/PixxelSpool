// "Preview" of "Live in 3D" in the news: the real window (live3d.js) with the real 3D view, only the printer and its print
// are made up here. A small rocket grows from its middle to its tip, stands there finished, and starts again. Nothing is asked of the server.
function openDemoLive3d() {
  const { head, buf } = demoRocket(), all = head.layers.length, LAYER = 550, still = calmOn(); let k = still ? Math.round(all * .6) : Math.round(all * .34), wait = 0;
  // the printer as the server would tell it; the time left is that of the example itself
  const p = { id: "demo", name: L("Small rocket"), printer_name: "H2C", connected: true, state: "running", live3d: { sha: "demo", plate: 1, colors: null } };
  const tell = () => { const done = k >= all; Object.assign(p, { state: done ? "finish" : "running", layer: Math.min(k, all), layers: all, progress: Math.min(99, 100 * k / all), remaining_min: Math.ceil((all - k) * LAYER / 60000) }); };
  tell(); const win = live3dOpen(p.id, { p, head, buf }); if (!win) return;
  const own = live3d, tiles = win.wrap.querySelector("[data-l3tiles]"); tiles.style.minHeight = `${tiles.offsetHeight}px`;      // the window stays as large when it is finished
  const t = !still && setInterval(() => {
    if (live3d !== own) return clearInterval(t);
    if (k >= all && ++wait * LAYER < 9000) return;
    k = k >= all ? 6 : k + 1; if (k < all) wait = 0; tell(); live3dSync();
  }, LAYER);
}
// The rocket in the form toolpath.py gives its paths (16 bytes each, see v3dVase): two walls with a light filling, three fins, a window
function demoRocket() {
  const H = .5, N = 84, W = .9, TAU = 2 * Math.PI, TOP = 66, O = 60, WHITE = 0, RED = 1, BLUE = 2, rows = [], layers = [], z = [];
  // how thick the body is at a height: a belly, and a tip that closes roundly
  const body = (h) => h < 26 ? 8.5 + 3.5 * Math.sin(h / 26 * Math.PI / 2) : 12 * Math.sqrt(Math.max(0, 1 - ((h - 26) / (TOP + 1 - 26)) ** 1.9));
  const tint = (h, a, r) => { const x = r * Math.atan2(Math.sin(a), Math.cos(a)), y = h - 37, d = Math.hypot(x, y); return d < 3.4 ? BLUE : d < 5 || h > 52 || h > 9 && h < 12 ? RED : WHITE; };
  const line = (a, b, h, col) => rows.push([a[0], a[1], b[0], b[1], h, col]);
  for (let n = 1; n * H <= TOP; n++) {
    const h = n * H, r = body(h) - W / 2, at = (i, q) => [q * Math.cos(i / N * TAU), q * Math.sin(i / N * TAU)];
    if (r < W * .6) { line([-.3, 0], [.3, 0], h, RED); layers.push(rows.length); z.push(h); continue; }
    // the filling: every line on the lowest layers and near the tip, further up every fifth
    const q = r - W * 1.5, step = n < 4 || h > TOP - 4 ? W : W * 5, up = n % 2;
    for (let s = -Math.floor(q / step) * step, turn = 0; q > W && s <= q; s += step, turn ^= 1) { const e = Math.sqrt(Math.max(0, q * q - s * s)), a = up ? [-e, s] : [s, -e], b = up ? [e, s] : [s, e]; if (e > .3) line(turn ? b : a, turn ? a : b, h, h > 52 ? RED : WHITE); }
    for (const w of r > W * 1.6 ? [r - W, r] : [r]) for (let i = 0; i < N; i++) line(at(i, w), at(i + 1, w), h, tint(h, (i + .5) / N * TAU, r));
    // the fins stand out at the foot and lean back to the body
    if (h <= 27) for (let f = 0; f < 3; f++) {
      const a = (f + .5) / 3 * TAU, c = Math.cos(a), s = Math.sin(a), far = r + 10 * Math.sqrt(1 - (h / 27.5) ** 2), near = r - .2, t = W * .52, pt = (x, y) => [x * c - y * s, x * s + y * c];
      if (far - near > 1) { line(pt(near, -t), pt(far, -t), h, RED); line(pt(far, -t), pt(far, t), h, RED); line(pt(far, t), pt(near, t), h, RED); }
    }
    layers.push(rows.length); z.push(h);
  }
  const buf = new ArrayBuffer(rows.length * 16), w = new Uint16Array(buf), by = new Uint8Array(buf);
  rows.forEach((q, i) => { for (let j = 0; j < 4; j++) w[i * 8 + j] = Math.round((q[j] + O) * 100); w[i * 8 + 4] = Math.round(q[4] * 100); by.set([W * 100, H * 100, q[5], 0], i * 16 + 12); });
  return { head: { count: rows.length, layers, z, box: [-20, -20, 0, 20, 20, TOP], origin: [-O, -O], colors: ["#F4F1EA", "#E8403A", "#4C8DFF"] }, buf };
}
(window.NEWS_DEMOS ||= {}).live3d = openDemoLive3d;
