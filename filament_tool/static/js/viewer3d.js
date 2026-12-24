// 3D preview, printing again
// "Print again": printer (only those that can print it now), plate, a slot for each filament (suggested: same
// material, closest color), bed leveling and timelapse; the build plate has to be empty
// 3D preview of a print (toolpath.py): every extruded path a thin box, drawn with WebGL2 (one instance per segment).
// Dragging turns it, pinching or the wheel zooms, two fingers or the right mouse button move it, a double click
// resets the view; the slider shows the print up to a layer. viewer3d(box) → { load(url), colors(m), live(st), dispose() }.
// live(st) (live3d.js): the print grows with the printer. What is still to come stays see-through, a nozzle stands where it
// prints and what it has just laid down glows. The printer only tells the layer: how far it is within that one is reckoned from the time left.
// It opens close to the nozzle, draws back while the print grows up to now, and turns slowly until someone takes hold of it.
// viewer3d(box, { film }) shows a print made up here instead (v3dVase), over and over: the picture of the news about it.
// how much of a big print the 3D view shows (Options › Appearance, per device): std, ext or max (toolpath.DETAIL);
// "auto": phones std, computers and tablets ext
const v3dDetail = () => {
  const v = pref("v3dDetail", "auto");
  if (["std", "ext", "max"].includes(v)) return v;
  return matchMedia("(pointer: coarse)").matches && Math.min(screen.width, screen.height) < 600 ? "std" : "ext";
};
function viewer3d(box, { film = false } = {}) {
  box.innerHTML = `<div class="v3d"><canvas tabindex="0" role="img" aria-label="${esc(L("3D view: drag to turn, scroll or pinch to zoom."))}"></canvas><p class="v3dmsg sub"></p></div>
    <div class="v3dbar" hidden><input type="range" min="1" step="1" aria-label="${esc(L("Layer"))}"><span class="sub"></span><button type="button" class="small v3dnow" hidden>${esc(L("Back to live"))}</button></div>
    <p class="v3dthin sub" role="status" hidden><span></span> <button type="button" class="linkbtn">${esc(L("Show everything"))}</button><small hidden>${esc(L("May stutter on a phone."))}</small></p>`;
  const cv = box.querySelector("canvas"), msg = box.querySelector(".v3dmsg"), bar = box.querySelector(".v3dbar"), rng = bar.querySelector("input"), lab = bar.querySelector("span");
  const thin = box.querySelector(".v3dthin"), thinBtn = thin.querySelector("button"), thinPhone = thin.querySelector("small");
  // while loading: a small print head lays down layer after layer
  const LOAD = `<span class="v3dload" aria-hidden="true"><span class="v3dplate"></span><span class="v3dstack">${"<i></i>".repeat(7)}</span>
    <b><svg viewBox="0 0 14 17"><rect x="1" y="0" width="12" height="7.5" rx="2.2" fill="currentColor"/><rect x="4" y="7" width="6" height="3" fill="currentColor" opacity=".8"/><path d="M4.3 10h5.4l-1.9 6.2H6.2z" fill="currentColor"/></svg></b></span>`;
  const say = (t, busy) => { msg.innerHTML = t ? `${busy ? LOAD : ""}<span>${esc(t)}</span>` : ""; msg.hidden = !t; };
  const gl = cv.getContext("webgl2", { antialias: true });
  if (film) { box.classList.add("v3dfilm"); cv.tabIndex = -1; }
  if (!gl && film) { box.innerHTML = ""; return null; }
  if (!gl) { say(L("This browser cannot show the 3D view.")); return { load() {}, colors() {}, live() {}, dispose() {} }; }
  const shader = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
  const program = (vs, fs) => {
    const p = gl.createProgram(); gl.attachShader(p, shader(gl.VERTEX_SHADER, vs)); gl.attachShader(p, shader(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  };
  // the light, in the space of the camera: it goes along when the print is turned. fire: what is still hot, tone: keeps bright spots from burning out
  const LIGHT = `const vec3 KEY = vec3(.5, .6, .62), RIM = vec3(-.89, .26, -.37);
    vec3 fire(float h) { return mix(vec3(1., .16, .02), vec3(1., .86, .45), h * h); }
    vec3 tone(vec3 c) { c = c * (1. + c * .12) / (1. + c * .55); return pow(clamp(c * 1.32, 0., 1.), vec3(.86)); }`;
  // everything that lives on the graphics card; made again when the browser took the card away and gave it back
  let P, F, Z, H, uP, uF, uZ, uH, vao, fvao, nvao, segs, pal, corners = 0;
  const from = (first) => {      // draw from this segment on; one empty segment lies before the first and one after the last (each looks at its neighbours)
    gl.bindBuffer(gl.ARRAY_BUFFER, segs);
    [[1, 4, gl.UNSIGNED_SHORT, 16], [2, 2, gl.UNSIGNED_SHORT, 24], [3, 4, gl.UNSIGNED_BYTE, 28], [4, 4, gl.UNSIGNED_SHORT, 0], [5, 4, gl.UNSIGNED_SHORT, 32]].forEach(([loc, n, type, off]) => gl.vertexAttribPointer(loc, n, type, false, 16, off + first * 16));
  };
  const build = () => {
    // corner of the box: along (0 start, 1 end), side (-1/1), up (0 bottom, 1 top), face (0 top, 1 side, 2 bottom, 3 end).
    // pal: a row for each filament, from the bottom of the print to its top (one color, or those of a gradient spool)
    P = program(`#version 300 es
      layout(location=0) in vec4 c; layout(location=1) in vec4 s; layout(location=2) in vec2 zl; layout(location=3) in vec4 m; layout(location=4) in vec4 s0; layout(location=5) in vec4 s1;
      uniform mat4 mv, pr; uniform vec2 org, fresh; uniform sampler2D pal; uniform float high, mir, part; uniform int last;
      out vec3 col, side, along, E; out vec2 q; out float hot; flat out float face;
      void main() {
        vec2 a = s.xy * .01 + org, b = s.zw * .01 + org, d = b - a;
        float l = length(d); d = l > 1e-5 ? d / l : vec2(1., 0.);
        if (gl_InstanceID == last) b = mix(a, b, part);
        // where the path before or after goes on from this one, both meet in the middle of the bend: curves are smooth
        vec2 o = c.x < .5 ? s0.zw - s0.xy : s1.zw - s1.xy, gap = c.x < .5 ? s0.zw - s.xy : s1.xy - s.zw; float ol = length(o); o = ol > 0. ? o / ol : -d;
        bool join = dot(gap, gap) < 9. && dot(o, d) > .3 && !(gl_InstanceID == last && c.x > .5);
        vec2 dn = join ? normalize(d + o) : d, n = vec2(-dn.y, dn.x);
        float w = max(m.x, 10.) * .01, h = max(m.y, 4.) * .01, z = zl.x * .01 - h + c.z * h;
        vec2 p = mix(a, b, c.x) + (join ? n / dot(dn, d) : n + d * (c.x * 2. - 1.) * c.y) * c.y * w * .5;
        hot = fresh.y > 0. ? clamp((float(gl_InstanceID) + c.x - fresh.x) / fresh.y, 0., 1.) : 0.;
        side = mat3(mv) * vec3(n * c.y, 0.); along = mat3(mv) * vec3(d * (c.x * 2. - 1.), 0.); q = vec2(c.y, c.z * 2. - 1.); face = c.w;
        col = textureLod(pal, vec2((clamp(zl.x * .01 / high, 0., 1.) * 63. + .5) / 64., (min(m.z, 31.) + .5) / 32.), 0.).rgb;
        vec4 e = mv * vec4(p, z * mir, 1.); E = e.xyz; gl_Position = pr * e;
      }`, `#version 300 es
      precision highp float; in vec3 col, side, along, E; in vec2 q; in float hot; flat in float face;
      uniform vec4 ghost, tip; uniform vec3 up; uniform float glow, heat; out vec4 o; ${LIGHT}
      void main() {
        // a path is round: its faces are shaded like that, with a groove to the next one, as long as it is wide enough on the screen
        float x = face < .5 ? q.x : q.y, k = face < 1.5 ? 1. - smoothstep(.3, 1.1, fwidth(x)) : 0., r = x * .82 * k;
        vec3 sd = normalize(side), N = face < .5 ? (abs(q.x) > .001 ? normalize(side / abs(q.x)) * r * sign(q.x) + up * sqrt(1. - r * r) : up) : face < 1.5 ? sd * sqrt(1. - r * r) + up * r : face < 2.5 ? -up : normalize(along);
        N = normalize(N);
        float ao = mix(.9, 1. - .42 * smoothstep(.4, 1., abs(x)), k), w = .5 + .5 * dot(N, up);
        vec3 V = normalize(-E), K = normalize(KEY), R = normalize(RIM), a = mix(vec3(.034), vec3(1.), pow(col, vec3(1.6)));
        vec3 c = a * (vec3(.27, .29, .33) * (.6 + .8 * w) + vec3(1.0, .97, .91) * max(dot(N, K), 0.) + vec3(.20, .32, .55) * max(dot(N, R), 0.)) * ao;
        c += (vec3(1., .96, .9) * pow(max(dot(N, normalize(K + V)), 0.), 40.) * .34 + vec3(.45, .62, 1.) * pow(max(dot(N, normalize(R + V)), 0.), 28.) * .25) * ao;
        c += (a + .10) * vec3(.25, .33, .5) * pow(1. - max(dot(N, V), 0.), 3.) * .5;
        // dark filament would drown on the dark stage: it shines softly, as black plastic does
        float dark = 1. - smoothstep(.034, .16, dot(a, vec3(.3, .59, .11)));
        c += dark * .5 * ao * (vec3(.115, .125, .15) * (.25 + .75 * w * w) + vec3(.21, .22, .24) * pow(max(dot(N, normalize(K + V)), 0.), 5.) + vec3(.10, .15, .25) * pow(max(dot(N, normalize(R + V)), 0.), 4.));
        if (ghost.a > 0.) { o = vec4(mix(tone(c), ghost.rgb, .5) * ghost.a, ghost.a); return; }
        vec3 L = tip.xyz - E; float d = dot(L, L) * tip.w;
        c += (a + .05) * vec3(1., .42, .12) * glow * 2.4 / (1. + d * 26.) * (.35 + .65 * max(dot(N, normalize(L)), 0.));
        float h = exp((hot - 1.) * 4.) * heat * step(.0001, hot);
        o = vec4(tone(mix(c, fire(h) * 2.6, smoothstep(.02, .75, h))), 1.);
      }`);
    // the build plate: a grid every 10 mm that ends in the dark, the light of the nozzle on it, darker around the print
    F = program(`#version 300 es
      layout(location=0) in vec2 c; uniform mat4 mv, pr; uniform vec4 at; out vec2 p; void main() { p = at.xy + c * at.z; gl_Position = pr * mv * vec4(p, 0., 1.); }`, `#version 300 es
      precision highp float; in vec2 p; uniform vec4 at, tip, foot; uniform float glow, below; out vec4 o; ${LIGHT}
      float line(vec2 x) { vec2 g = abs(fract(x + .5) - .5), w = fwidth(x) * 1.1; return max((1. - smoothstep(0., w.x + .008, g.x)) * (1. - smoothstep(.2, .6, w.x)), (1. - smoothstep(0., w.y + .008, g.y)) * (1. - smoothstep(.2, .6, w.y))); }
      void main() {
        float r = length(p - at.xy) / at.w, near = length(max(abs(p - at.xy) - foot.xy, 0.)) / at.w;
        vec3 c = vec3(.055, .062, .078) + line(p / 10.) * .03 + line(p / 50.) * .02;
        c += vec3(.30, .36, .48) * pow(max(0., 1. - r / 3.4), 2.) * .3; c *= 1. - .6 * smoothstep(.55, .0, near);
        vec3 q = tip.xyz - vec3(p, 0.); c += vec3(1., .40, .10) * glow * .34 / (1. + dot(q, q) * tip.w * 3.2);
        float a = smoothstep(4.2, 1.2, r) * (below > .5 ? .3 : mix(.80, .96, smoothstep(.5, 1.8, r)));
        o = vec4(tone(c) * a, a);
      }`);
    // the nozzle: a brass tip under a dark heater block; its heat sink fades out upwards, so it does not hide the print
    Z = program(`#version 300 es
      layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in float k; uniform mat4 mv, pr; uniform vec4 at; out vec3 N, E; out float kk, h;
      void main() { N = mat3(mv) * n; kk = k; h = p.z; vec4 e = mv * vec4(p * at.w + at.xyz, 1.); E = e.xyz; gl_Position = pr * e; }`, `#version 300 es
      precision highp float; in vec3 N, E; in float kk, h; uniform vec3 up; uniform float al, glow; out vec4 o; ${LIGHT}
      void main() {
        vec3 n = normalize(N), v = normalize(-E), r = reflect(-v, n), b = kk < .5 ? vec3(.80, .52, .20) : kk < 1.5 ? vec3(.055, .058, .066) : vec3(.40, .42, .47);
        float shine = kk < .5 ? 1. : kk < 1.5 ? .16 : .9, u = dot(r, up);
        float sky = smoothstep(-.2, .95, u) * .55 + pow(max(dot(r, normalize(KEY)), 0.), 14.) * 2.2 + pow(max(dot(r, normalize(vec3(-.8, .3, .4))), 0.), 10.) * .8 + smoothstep(.12, 0., abs(u - .12)) * .25;
        vec3 c = b * (.16 + .75 * max(dot(n, normalize(KEY)), 0.)) + mix(vec3(.6), b * 1.5, step(kk, .5)) * sky * shine + (b + .06) * vec3(1., .42, .12) * glow * 1.7 * exp(-h * 4.2);
        float a = al * (1. - smoothstep(1.35, 2.5, h)); o = vec4(tone(c) * a, a);
      }`);
    // the light around its tip
    H = program(`#version 300 es
      uniform mat4 mv, pr; uniform vec3 at; uniform float px; void main() { vec4 e = mv * vec4(at, 1.); e.xyz *= .985; gl_Position = pr * e; gl_PointSize = px; }`, `#version 300 es
      precision highp float; uniform float glow; out vec4 o;
      void main() { float d = length(gl_PointCoord - .5) * 2.; o = vec4(vec3(1., .45, .13) * (pow(max(0., 1. - d), 2.6) * .5 + pow(max(0., 1. - d * 3.4), 2.) * .6) * glow, 0.); }`);
    const at = (p) => { const m = {}; return (n) => (m[n] ??= gl.getUniformLocation(p, n)); };
    uP = at(P), uF = at(F), uZ = at(Z), uH = at(H);
    const T = [], I = [];
    const face = (w, pts) => { const b = T.length / 4; pts.forEach((q) => T.push(q[0], q[1], q[2], w)); I.push(b, b + 1, b + 2, b, b + 2, b + 3); };
    face(0, [[0, -1, 1], [1, -1, 1], [1, 1, 1], [0, 1, 1]]);
    face(1, [[0, -1, 0], [1, -1, 0], [1, -1, 1], [0, -1, 1]]);
    face(1, [[0, 1, 0], [1, 1, 0], [1, 1, 1], [0, 1, 1]]);
    face(2, [[0, -1, 0], [1, -1, 0], [1, 1, 0], [0, 1, 0]]);
    face(3, [[0, -1, 0], [0, 1, 0], [0, 1, 1], [0, -1, 1]]);
    face(3, [[1, -1, 0], [1, 1, 0], [1, 1, 1], [1, -1, 1]]);
    vao = gl.createVertexArray(); gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(T), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 4, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint8Array(I), gl.STATIC_DRAW);
    segs = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, segs);
    [1, 2, 3, 4, 5].forEach((loc) => { gl.enableVertexAttribArray(loc); gl.vertexAttribDivisor(loc, 1); }); from(0);
    fvao = gl.createVertexArray(); gl.bindVertexArray(fvao);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    // rings of the nozzle from its tip up: [radius, height], the slope between them gives the normals; brass, heater block, steel
    const cone = [], SIDES = 48; nvao = gl.createVertexArray();
    const RINGS = [[[0, 0], [0.062, 0], [0.07, 0.012], [0.27, 0.24], [0.27, 0.42]], [[0.27, 0.34], [0.44, 0.36], [0.47, 0.39], [0.47, 0.86], [0.44, 0.89], [0.15, 0.89]],
      [[0.15, 0.89], [0.15, 1.02], ...[0, 1, 2, 3, 4, 5].flatMap((i) => [[0.42, 1.02 + i * 0.2], [0.42, 1.1 + i * 0.2], [0.15, 1.1 + i * 0.2], [0.15, 1.22 + i * 0.2]])]];
    RINGS.forEach((R, part) => { for (let r = 0; r + 1 < R.length; r++) for (let i = 0; i < SIDES; i++) {
      const [r0, z0] = R[r], [r1, z1] = R[r + 1], l = Math.hypot(r1 - r0, z1 - z0) || 1, a = i / SIDES * 2 * Math.PI, b = (i + 1) / SIDES * 2 * Math.PI;
      const v = (q, z, w) => cone.push(q * Math.cos(w), q * Math.sin(w), z, (z1 - z0) / l * Math.cos(w), (z1 - z0) / l * Math.sin(w), (r0 - r1) / l, part);
      v(r0, z0, a); v(r0, z0, b); v(r1, z1, b); v(r0, z0, a); v(r1, z1, b); v(r1, z1, a);
    } });
    gl.bindVertexArray(nvao); gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(cone), gl.STATIC_DRAW); corners = cone.length / 7;
    [[0, 3, 0], [1, 3, 12], [2, 1, 24]].forEach(([loc, n, off]) => { gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, n, gl.FLOAT, false, 28, off); });
    pal = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, pal);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.bindVertexArray(null);
  };
  build();

  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const unit = (a) => { const l = Math.hypot(...a) || 1; return a.map((v) => v / l); };
  const mul = (a, b) => { const o = []; for (let i = 0; i < 4; i++) for (let j = 0; j < 4; j++) { let s = 0; for (let k = 0; k < 4; k++) s += a[k * 4 + j] * b[i * 4 + k]; o[i * 4 + j] = s; } return o; };
  const FOV = 0.6;
  let head = null, upto = 0, part = 1, raf = 0, token = 0, dead = false, lost = false, seen = true, eco = 0;      // part: how much of the last path is there; eco: this device is slow
  const cam = { t: [0, 0, 0], d: 100, yaw: -2.1, pitch: 0.55, r: 50 };
  const reset = () => {
    const b = head?.box; if (!b) return;
    cam.t = [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2];
    cam.r = Math.max(5, Math.hypot(b[3] - b[0], b[4] - b[1], b[5] - b[2]) / 2);
    cam.d = cam.r / Math.sin(FOV / 2) * (film ? 0.82 : 1.05); cam.yaw = -2.1; cam.pitch = film ? 0.36 : 0.55;
  };
  const calm = () => calmOn() || matchMedia("(prefers-reduced-motion: reduce)").matches;
  const view = () => {
    const cp = Math.cos(cam.pitch), e = [cam.t[0] + cam.d * cp * Math.cos(cam.yaw), cam.t[1] + cam.d * cp * Math.sin(cam.yaw), cam.t[2] + cam.d * Math.sin(cam.pitch)];
    const z = unit(sub(e, cam.t)), x = unit(cross([0, 0, 1], z)), y = cross(z, x);
    return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1];
  };
  const render = () => {
    raf = 0; if (dead || lost || !seen) return;
    const dpr = Math.min(window.devicePixelRatio || 1, eco > 1 ? 1.25 : 2), w = Math.round(cv.clientWidth * dpr), h = Math.round(cv.clientHeight * dpr);
    if (!w || !h) return;
    if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    gl.viewport(0, 0, w, h); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    if (!head?.count) return;
    const v = view(), n = cam.d * 0.02, f = cam.d + cam.r * 9, t = 1 / Math.tan(FOV / 2), below = cam.t[2] + cam.d * Math.sin(cam.pitch) < 0;
    const pr = [t * h / w, 0, 0, 0, 0, t, 0, 0, 0, 0, (f + n) / (n - f), -1, 0, 0, 2 * f * n / (n - f), 0], up = [v[8], v[9], v[10]];
    const use = (p, q) => { gl.useProgram(p); gl.uniformMatrix4fv(q("mv"), false, v); gl.uniformMatrix4fv(q("pr"), false, pr); };
    const on = lv && !lv.hold, tip = on && lv.noz > 0.01 && tipNow() || null, glow = on ? lv.heat * 0.9 : 0, warm = on && lv.heat > 0.01 && upto ? freshFrom() : upto;
    const lit = glow > 0.01 && tipNow() || [0, 0, 0], reach = 1 / Math.max(0.01, (cam.d * 0.17) ** 2);      // how far its light goes: 1 / mm²
    const eye = [0, 1, 2].map((i) => v[i] * lit[0] + v[4 + i] * lit[1] + v[8 + i] * lit[2] + v[12 + i]);
    gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    const body = (mir, to) => {
      use(P, uP); gl.uniform2f(uP("org"), head.origin[0], head.origin[1]); gl.uniform1f(uP("high"), Math.max(0.1, head.box[5])); gl.uniform1f(uP("mir"), mir);
      gl.uniform3f(uP("up"), up[0] * mir, up[1] * mir, up[2] * mir); gl.uniform4f(uP("ghost"), 0, 0, 0, 0); gl.uniform4f(uP("tip"), ...eye, reach);
      gl.uniform1f(uP("glow"), mir > 0 ? glow : 0); gl.uniform1f(uP("heat"), on ? lv.heat : 0); gl.uniform1i(uP("last"), upto - 1); gl.uniform1f(uP("part"), part);
      gl.uniform2f(uP("fresh"), warm, upto - warm);       // the first path that still glows, and how many do
      gl.bindVertexArray(vao); gl.drawElementsInstanced(gl.TRIANGLES, 36, gl.UNSIGNED_BYTE, 0, to);
    };
    // the plate mirrors the lowest part of the print
    if (!below && !eco) body(-1, Math.min(upto, head.low));
    use(F, uF); gl.uniform4f(uF("at"), mid[0], mid[1], cam.r * 4.3, cam.r); gl.uniform4f(uF("foot"), mid[3], mid[4], 0, 0); gl.uniform4f(uF("tip"), ...lit, reach * 0.4);
    gl.uniform1f(uF("glow"), glow); gl.uniform1f(uF("below"), below ? 1 : 0);
    gl.enable(gl.BLEND); gl.disable(gl.DEPTH_TEST); gl.bindVertexArray(fvao); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.enable(gl.DEPTH_TEST); gl.disable(gl.BLEND); gl.clear(gl.DEPTH_BUFFER_BIT);
    body(1, upto);
    if (lv) {
      if (tip) {       // before what is still to come, which would hide it; where it fades out it hides nothing itself
        use(Z, uZ); const size = Math.hypot(head.wide / (film ? 0.073 : 0.1), cam.d * (film ? 0.1 : 0.075));        // as big as a real one close up, still to be seen from afar
        gl.uniform4f(uZ("at"), tip[0], tip[1], tip[2] + (1 - lv.noz) * cam.r * 0.9, size); gl.uniform3f(uZ("up"), ...up); gl.uniform1f(uZ("al"), lv.noz); gl.uniform1f(uZ("glow"), glow);
        gl.enable(gl.BLEND); gl.enable(gl.CULL_FACE); gl.bindVertexArray(nvao); gl.drawArrays(gl.TRIANGLES, 0, corners); gl.disable(gl.CULL_FACE);
        use(H, uH); gl.uniform3f(uH("at"), ...tip); gl.uniform1f(uH("px"), Math.min(700, h * 0.42)); gl.uniform1f(uH("glow"), glow * lv.noz);
        if (!below) gl.disable(gl.DEPTH_TEST); gl.drawArrays(gl.POINTS, 0, 1); gl.enable(gl.DEPTH_TEST);
        gl.disable(gl.BLEND);
      }
      if (upto < head.count && !film && lv.ghost > 0.01) {       // still to come: only its nearest surface, see-through (first its depth, then its colour)
        use(P, uP); gl.bindVertexArray(vao);
        from(upto); const rest = () => gl.drawElementsInstanced(gl.TRIANGLES, 36, gl.UNSIGNED_BYTE, 0, head.count - upto);
        gl.uniform4f(uP("ghost"), 0.72, 0.8, 0.95, 0.13 * lv.ghost); gl.uniform1i(uP("last"), -1); gl.uniform2f(uP("fresh"), 0, 0);
        gl.colorMask(false, false, false, false); rest(); gl.colorMask(true, true, true, true);
        gl.enable(gl.BLEND); gl.depthFunc(gl.LEQUAL); rest(); gl.depthFunc(gl.LESS); gl.disable(gl.BLEND); from(0);
      }
    }
    gl.bindVertexArray(null);
  };
  const draw = () => { if (!raf && !dead) raf = requestAnimationFrame(render); };
  const showLayer = (k) => {
    const ls = head.layers; k = Math.max(1, Math.min(ls.length, k)); rng.value = k; upto = ls[k - 1] || 0; part = 1; if (lv && far) lv.at = upTo(upto);
    layerText(k); draw();
  };
  const layerText = (k) => { const z = head.z?.[k - 1]; lab.textContent = L("Layer {0}/{1}", k, head.layers.length) + (z != null ? ` · ${nfix(z, 2)} mm` : ""); };
  const nowBtn = bar.querySelector(".v3dnow");
  rng.oninput = () => { if (lv) { mine(); lv.hold = true; nowBtn.hidden = false; } showLayer(+rng.value); };
  nowBtn.onclick = (e) => { e.stopPropagation(); if (lv) lv.hold = false; nowBtn.hidden = true; wake(); };
  const mine = () => { if (lv) { lv.mine = true; lv.intro = 0; } };       // someone takes hold of the view
  // following a running print: st { layer, layers (as the printer counts them), left (seconds), run (it prints right now), done }
  // far: how far the nozzle has travelled (mm) at the end of each path; lv.at counts in it, so it moves evenly also along a long path
  let lv = null, xy = null, far = null, loop = 0, mid = [0, 0, 0, 0, 0];
  const upTo = (i) => i > 0 ? far[i - 1] : 0;
  const seek = (mm) => {
    if (mm <= 0) { upto = 0; part = 1; return; }
    let a = 0, b = head.count - 1; while (a < b) { const m = (a + b) >> 1; if (far[m] < mm) a = m + 1; else b = m; }
    const len = far[a] - upTo(a); upto = a + 1; part = len > 0 ? Math.min(1, (mm - upTo(a)) / len) : 1;
  };
  const tipNow = () => { const i = (upto - 1) * 8; return xy && upto > 0 && [(xy[i] + (xy[i + 2] - xy[i]) * part) * 0.01 + head.origin[0], (xy[i + 1] + (xy[i + 3] - xy[i + 1]) * part) * 0.01 + head.origin[1], xy[i + 4] * 0.01]; };
  // what was laid down last glows: a few times across the print, within this layer; less from close by
  const freshFrom = () => {
    let first = 0, i = upto - 1; for (const e of head.layers) { if (e >= upto) break; first = e; }
    if (film) first = 0;
    const stop = upTo(upto) - Math.min(cam.r * 4, cam.d * 1.6); while (i > first && far[i - 1] > stop) i--;
    return Math.max(0, i);
  };
  const fileLayer = () => { const n = head.layers.length, { layer, layers } = lv.st; return Math.max(0, Math.min(n, Math.abs((layers || n) - n) > 2 ? Math.round(layer * n / layers) : layer)); };
  const measure = () => {
    let sum = 0; far = new Float32Array(head.count);
    for (let i = 0; i < head.count; i++) far[i] = sum += Math.hypot(xy[i * 8 + 2] - xy[i * 8], xy[i * 8 + 3] - xy[i * 8 + 1]) * 0.01;
  };
  const goal = (now) => {
    if (lv.st.done) return far[head.count - 1];
    const k = fileLayer(); if (!k) return 0;
    if (lv.k !== k) { lv.k = k; lv.spent = 0; lv.t = now; }
    if (lv.st.run) lv.spent += now - lv.t;
    lv.t = now;
    const a = upTo(head.layers[k - 2] || 0), len = upTo(head.layers[k - 1]) - a, rest = far[head.count - 1] - a;
    const secs = lv.st.left > 0 && rest > 0 ? Math.max(3, lv.st.left * len / rest) : 60;
    return a + len * Math.min(0.97, lv.spent / 1000 / secs);
  };
  // the opening: NEAR seconds close to the nozzle at a lower layer, then back to the whole print, which grows up to now until WHOLE
  const NEAR = 2.8, WHOLE = 7, ease = (a, b, x) => { x = Math.max(0, Math.min(1, (x - a) / (b - a))); return x * x * (3 - 2 * x); }, mix = (a, b, k) => a + (b - a) * k;
  const opening = (now) => {
    const k = lv.st.done ? head.layers.length : fileLayer(); lv.intro = 0;
    if (calm() || !(lv.st.run || film) || k < 4) return;
    reset(); const s0 = upTo(head.layers[Math.max(0, Math.round(k * (film ? 0.22 : 0.35)) - 1)]); seek(s0 + 0.01); const p = tipNow();
    lv.intro = now; lv.at = lv.s0 = s0; lv.aim = [...p]; lv.end = { t: [...cam.t], d: cam.d, pitch: cam.pitch }; lv.near = Math.min(cam.d * 0.5, head.wide * 28);
    lv.yaw = Math.atan2(p[1] - mid[1], p[0] - mid[0]) + 0.95; lv.noz = lv.heat = 1; lv.ghost = 0;
  };
  // the loop runs only while there is something to follow: not out of sight, not for a print that stands still. A finished
  // print turns round once. wake() starts it again
  const wake = () => { if (lv && !loop && !dead && !lost && seen) { lv.last = 0; loop = requestAnimationFrame(follow); } };
  const follow = (now) => {
    loop = 0; if (dead || lost || !seen || !lv) return;
    let busy = false;
    if (film && !cv.isConnected) return stop();
    const raw = (now - (lv.last || now)) / 1000, dt = Math.min(0.1, raw); lv.last = now;
    if (head?.count && far && !lv.hold && cv.clientWidth) {
      if (lv.fresh) { lv.fresh = false; opening(now); }
      const to = goal(now), t = lv.intro ? (now - lv.intro) / 1000 : 0, off = to - lv.at, quick = lv.intro && t > NEAR || !lv.intro && Math.abs(off) > cam.r * 3;
      if (lv.intro) {
        const v = lv.near * 0.95, x = Math.max(0, Math.min(1, (t - NEAR) / (WHOLE - NEAR))), s = lv.s0 + v * Math.min(t, NEAR);
        lv.at = s + (to - s) * (0.55 * ease(0, 1, x) + 0.45 * x * x * x) + Math.min(v * Math.max(0, t - NEAR), v * 0.9) * (1 - x);
      } else lv.at = calm() || Math.abs(off) < 0.05 ? to : lv.at + off * Math.min(1, dt * 3);
      seek(Math.min(lv.at, far[head.count - 1]));
      if (lv.intro) {
        const k = ease(NEAR - 0.4, WHOLE - 0.2, t), p = tipNow(), e = lv.end, g = 1 - Math.exp(-dt * 7);
        if (t < NEAR + 0.6) lv.aim = lv.aim.map((x, i) => x + (p[i] - x) * g);
        cam.t = [mix(lv.aim[0], e.t[0], k), mix(lv.aim[1], e.t[1], k), mix(lv.aim[2] + lv.near * 0.06, e.t[2], k)];
        cam.d = Math.exp(mix(Math.log(lv.near), Math.log(e.d), k)); cam.pitch = mix(film ? 0.3 : 0.42, e.pitch, k); cam.yaw = lv.yaw += dt * (0.12 + 0.5 * k * (1 - k) * 4);
        if (film ? t > WHOLE + 5 : t > WHOLE) { if (film) opening(now); else lv.intro = 0; }
        if (film) cv.style.opacity = Math.min(1, t / 0.5, Math.max(0, (WHOLE + 5 - t) / 0.6));
      } else if (turning()) { cam.yaw += dt * 0.12; if (!lv.st.run) lv.round += Math.min(1, raw) * 0.12; }
      // while it grows quickly the nozzle is out of the way
      const near = (x, goal, speed) => Math.abs(goal - x) < 0.004 ? goal : x + (goal - x) * Math.min(1, dt * speed);
      const prints = lv.st.run && upto > 0 && fileLayer() > 0, noz = lv.noz, heat = lv.heat, ghost = lv.ghost;
      lv.noz = near(lv.noz, (film ? t < NEAR + 0.3 : prints && !(lv.intro && t > NEAR + 0.3 && t < WHOLE - 0.5) && !(quick && !lv.intro)) ? 1 : 0, 3);
      lv.heat = near(lv.heat, (film ? t < WHOLE : prints) ? 1 : 0, 2); lv.ghost = near(lv.ghost ?? 1, lv.intro && t < NEAR ? 0 : 1, 1.5);
      // a big print, a phone: fewer pictures a second, and less around it once they come late
      const every = head.count > 350000 ? 60 : head.count > 120000 ? 28 : 0, turns = lv.intro || turning();
      busy = lv.st.run || turns || Math.abs(off) > 0.02 || noz !== lv.noz || heat !== lv.heat || ghost !== lv.ghost || !!lv.redo;
      if (now - (lv.drawn || 0) > every && (turns || Math.abs(off) > 0.02 || noz !== lv.noz || heat !== lv.heat || ghost !== lv.ghost || lv.redo)) {
        if (raw > 0.05 && raw < 0.5) { if (++lv.late > 25) { eco = Math.min(2, eco + 1); lv.late = 0; } } else if (lv.late) lv.late -= 0.25;
        lv.redo = false; lv.drawn = now; let k = head.layers.findIndex((e) => e >= upto) + 1; if (!k) k = head.layers.length;
        rng.value = lv.st.done || quick || lv.intro ? k : fileLayer() || 1; if (!film) layerText(+rng.value); cancelAnimationFrame(raf); render();
      }
    }
    if (busy) loop = requestAnimationFrame(follow);
  };
  const turning = () => !lv.mine && !calm() && (lv.st.run || lv.st.done && lv.round < 2 * Math.PI);
  const live = (st) => {
    if (!lv) lv = { at: 0, spent: 0, t: performance.now(), hold: false, noz: 0, heat: 0, ghost: 1, late: 0, fresh: true, round: 0 };
    if (lv.st?.run !== st.run) lv.redo = true;
    if (st.run) lv.round = 0;
    lv.st = st; wake();
  };
  const ro = new ResizeObserver(() => { draw(); wake(); }); ro.observe(cv);
  const io = new IntersectionObserver((es) => { seen = es.at(-1).isIntersecting; if (seen) { draw(); wake(); } }, { rootMargin: "80px" }); io.observe(cv);
  // turning, zooming and moving: pointers on the canvas, wheel, keys
  const pts = new Map();
  const pan = (dx, dy) => {
    const v = view(), s = cam.d * 2 * Math.tan(FOV / 2) / (cv.clientHeight || 1);
    for (let i = 0; i < 3; i++) cam.t[i] += (-dx * v[i * 4] + dy * v[i * 4 + 1]) * s;
  };
  const zoom = (k) => { cam.d = Math.max(cam.r * 0.05, Math.min(cam.r * 12, cam.d * k)); };
  cv.onpointerdown = (e) => { mine(); cv.setPointerCapture(e.pointerId); pts.set(e.pointerId, { x: e.clientX, y: e.clientY, pan: e.button === 2 || e.shiftKey || e.ctrlKey || e.metaKey }); };
  cv.onpointermove = (e) => {
    const p = pts.get(e.pointerId); if (!p) return;
    const dx = e.clientX - p.x, dy = e.clientY - p.y;
    if (pts.size === 1) {
      if (p.pan) pan(dx, dy); else { cam.yaw -= dx * 0.008; cam.pitch = Math.max(-1.5, Math.min(1.5, cam.pitch + dy * 0.008)); }
    } else {
      const o = [...pts].find(([id]) => id !== e.pointerId)[1];
      const d0 = Math.hypot(p.x - o.x, p.y - o.y), d1 = Math.hypot(e.clientX - o.x, e.clientY - o.y);
      if (d0 > 0 && d1 > 0) zoom(d0 / d1);
      pan(dx / 2, dy / 2);
    }
    p.x = e.clientX; p.y = e.clientY; draw();
  };
  cv.onpointerup = cv.onpointercancel = (e) => pts.delete(e.pointerId);
  cv.oncontextmenu = (e) => e.preventDefault();
  cv.ondblclick = () => { reset(); if (lv) { lv.mine = false; lv.round = 0; } draw(); wake(); };
  cv.addEventListener("wheel", (e) => { e.preventDefault(); mine(); zoom(Math.exp(e.deltaY * (e.deltaMode ? 0.12 : 0.0035))); draw(); }, { passive: false });
  cv.onkeydown = (e) => {
    const k = { ArrowLeft: () => (cam.yaw += 0.15), ArrowRight: () => (cam.yaw -= 0.15), ArrowUp: () => (cam.pitch = Math.min(1.5, cam.pitch + 0.15)),
      ArrowDown: () => (cam.pitch = Math.max(-1.5, cam.pitch - 0.15)), "+": () => zoom(0.75), "=": () => zoom(0.75), "-": () => zoom(1.33), 0: reset }[e.key];
    if (k) { e.preventDefault(); e.stopPropagation(); mine(); k(); draw(); }
  };
  // a big print leaves out what is hidden inside (toolpath.py, "thinned"): say what, "Show everything" loads it all
  let base = "";
  const hint = (hd, err) => {
    const h = hd?.hidden || [], inf = h.includes(1) || h.includes(2), walls = h.includes(3);
    thin.hidden = !err && !hd?.thinned;
    thinBtn.hidden = !!(err || hd?.full);
    thinPhone.hidden = thinBtn.hidden || !matchMedia("(pointer: coarse)").matches;
    thin.firstElementChild.textContent = err || (hd?.full ? L("This print is too big to show everything: some inner parts stay hidden.")
      : inf && walls ? L("Infill and inner walls are hidden so the 3D view stays smooth.") : inf ? L("Infill is hidden so the 3D view stays smooth.")
      : L("Some details are left out so the 3D view stays smooth."));
  };
  thinBtn.onclick = (e) => { e.stopPropagation(); load(base, true); };
  // the colours of the file, or those really printed (recol: [[filament id, from, to, the colours of a gradient spool]]; T0 is filament 1).
  // Nobody can tell where on a gradient spool a print begins: it goes through its colours once, from the plate to the top
  let recol = null;
  const setCols = (hd) => {
    const want = (hd.colors || []).map((c) => [c]); for (const [id, , to, all] of recol || []) want[id - 1] = all?.length > 1 ? all : [to];
    const px = new Uint8Array(64 * 32 * 4).fill(153), rgb = (c) => { const m = /^#?([0-9a-f]{6})/i.exec(c || ""); return m ? [0, 2, 4].map((j) => parseInt(m[1].slice(j, j + 2), 16)) : [153, 153, 153]; };
    want.slice(0, 32).forEach((cs, i) => { const c = (cs || [""]).map(rgb); for (let x = 0; x < 64; x++) {
      const t = x / 63 * (c.length - 1), k = Math.min(Math.floor(t), c.length - 2), a = c[Math.max(0, k)], b = c[Math.max(0, k) + 1] || a, f = c.length > 1 ? t - k : 0;
      for (let j = 0; j < 3; j++) px[(i * 64 + x) * 4 + j] = a[j] + (b[j] - a[j]) * f;
    } });
    gl.bindTexture(gl.TEXTURE_2D, pal); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 64, 32, 0, gl.RGBA, gl.UNSIGNED_BYTE, px);
  };
  const colors = (m) => { recol = m || null; if (head) { setCols(head); draw(); } };
  // the paths of a print (toolpath.py) from `off` on in buf
  const upload = (buf, off) => { gl.bindBuffer(gl.ARRAY_BUFFER, segs); gl.bufferData(gl.ARRAY_BUFFER, buf.byteLength - off + 32, gl.STATIC_DRAW); gl.bufferSubData(gl.ARRAY_BUFFER, 16, new Uint8Array(buf, off)); };
  const put = (hd, buf, off, full, keep) => {
    gl.getError(); upload(buf, off);
    if (full && gl.getError() === gl.OUT_OF_MEMORY) throw new Error(L("This device has too little memory to show everything."));
    setCols(hd); const b = hd.box, by = new Uint8Array(buf, off), ws = Array.from({ length: 99 }, (_, i) => by[Math.floor(i / 99 * hd.count) * 16 + 12]).sort((x, y) => x - y);
    hd.wide = Math.max(0.2, ws[49] / 100);       // how wide a path is, mostly
    mid = [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, (b[2] + b[5]) / 2, (b[3] - b[0]) / 2, (b[4] - b[1]) / 2];
    const high = Math.max(6, Math.hypot(b[3] - b[0], b[4] - b[1]) * 0.35), li = (hd.z || []).findIndex((z) => z > high); hd.low = li > 0 ? hd.layers[li] : hd.count;       // what the plate mirrors
    eco = hd.count > 250000 && matchMedia("(pointer: coarse)").matches ? 1 : 0;
    head = hd; if (!keep) reset(); say("");
    if (lv) { xy = new Uint16Array(buf, off, hd.count * 8); measure(); lv.k = 0; }
    rng.max = hd.layers.length; bar.hidden = film || hd.layers.length < 2; showLayer(keep || hd.layers.length);
    if (lv && !lv.hold) { lv.at = upto = 0; lv.redo = lv.fresh = !keep; }       // it grows up to where the printer is
    wake();
  };
  async function load(url, full, again) {
    const keep = (full || again) && head ? +rng.value : 0;     // "Show everything": the same layer and view as before
    if (!full) base = url;
    const my = ++token; head = null; bar.hidden = true; thin.hidden = true; say(L("Loading the 3D view …"), true); draw();
    const slow = setTimeout(() => { if (my === token && !head) msg.insertAdjacentHTML("beforeend", `<small class="v3dslow">${esc(L("Big prints take a moment the first time."))}</small>`); }, 5000);
    try {
      const gz = typeof DecompressionStream === "function";
      const res = await fetch(url + (url.includes("?") ? "&" : "?") + `detail=${full ? "max" : v3dDetail()}&` + (gz ? "gz=1" : "gz=0"),
        full && AbortSignal.timeout ? { signal: AbortSignal.timeout(300000) } : {});
      if (!res.ok) { const d = await res.json().catch(() => ({})); throw new Error(tr(d.error || d.detail || "") || L("The 3D view could not be loaded.")); }
      const buf = gz ? await new Response(res.body.pipeThrough(new DecompressionStream("gzip"))).arrayBuffer() : await res.arrayBuffer();
      if (my !== token || dead) return;
      const hl = new DataView(buf).getUint32(0, true), hd = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, 4, hl)));
      if (!hd.count) { say(L("No paths found in this print file.")); return; }
      put(hd, buf, 4 + hl, full, keep); hint(hd);
    } catch (e) {
      if (my !== token || dead) return;
      const m = e.name === "TimeoutError" ? L("The 3D view could not be loaded.") : e.message || L("The 3D view could not be loaded.");
      if (!full) { say(m); return; }
      await load(base);       // everything failed: back to the lighter view, the reason beside it
      if (head && !dead) hint(head, m);
    } finally { clearTimeout(slow); }
  }
  // the graphics card can be taken away (a phone short of memory, many views): then everything on it is made again
  cv.addEventListener("webglcontextlost", (e) => { if (dead) return; e.preventDefault(); lost = true; cancelAnimationFrame(loop); cancelAnimationFrame(raf); loop = raf = 0; });
  cv.addEventListener("webglcontextrestored", () => {
    if (dead) return; lost = false;
    try { build(); } catch (e) { return say(L("The 3D view could not be loaded.")); }
    if (!head) return;      // still loading, its paths go to the new place
    if (film) upload(v3dVase().buf, 0); else if (xy) upload(xy.buffer, xy.byteOffset); else return load(base, head.full, true);
    setCols(head); if (lv) lv.redo = true; draw(); wake();
  });
  const stop = () => { if (dead) return; dead = true; cancelAnimationFrame(loop); cancelAnimationFrame(raf); token++; ro.disconnect(); io.disconnect(); gl.getExtension("WEBGL_lose_context")?.loseContext(); };
  if (film) {
    const v = v3dVase(); recol = v.recol; if (!calm()) live({ layer: v.head.layers.length, layers: v.head.layers.length, left: 0, run: false, done: true });
    put(v.head, v.buf, 0);
  }
  return { load, colors, live, dispose: stop };
}
// a print for the picture of the news: a twisted vase in one gradient filament, in the shape toolpath.py gives (16 bytes a path)
function v3dVase() {
  const R = 22, H = 58, N = 120, W = 1.6, TAU = 2 * Math.PI, rows = [], layers = [], z = [], put = (a, b, h, k) => rows.push([a[0], a[1], b[0], b[1], h, k]);
  const rad = (h, a) => { const t = h / H; return R * (0.8 + 0.34 * Math.sin(t * 3.5 + 0.25) + 0.2 * t * t) * (1 + 0.085 * Math.cos(6 * a + 3.4 * t)); }, pt = (h, i, k = 1) => { const a = i / N * TAU, r = rad(h, a) * k; return [r * Math.cos(a), r * Math.sin(a)]; };
  for (let k = 1; k <= 14; k++) for (let i = 0; i < N; i += 2) put(pt(0, i, k / 14.4), pt(0, i + 2, k / 14.4), 1, 0);
  for (let k = 0; k < H; k++) { for (let i = 0; i < N; i++) put(pt(k + i / N, i), pt(k + (i + 1) / N, i + 1), 1 + k + i / N, k); layers.push(rows.length); z.push(k + 1); }
  const buf = new ArrayBuffer(rows.length * 16), w = new Uint16Array(buf), by = new Uint8Array(buf), O = 60;
  rows.forEach((q, i) => { for (let j = 0; j < 4; j++) w[i * 8 + j] = Math.round((q[j] + O) * 100); w[i * 8 + 4] = Math.round(q[4] * 100); w[i * 8 + 5] = q[5]; by.set([W * 100, 104, 0, 0], i * 16 + 12); });
  const m = Math.max(...rows.map((q) => Math.hypot(q[0], q[1])));
  return { head: { count: rows.length, layers, z, box: [-m, -m, 0, m, m, H + 1], origin: [-O, -O], colors: ["#FF6A8B"] }, buf, recol: [[1, "", "", ["#FF3D7F", "#FF6A6B", "#FF9A4D", "#FFD05A"]]] };
}
// the plate picture shows the colours of the slicer. When the print took other slots, the picture is dyed: each pixel
// belongs to the file's colour it fits best, keeps its light and shade and gets the colour of the spool.
// m: [[filament id, colour of the file, colour printed]] (stats.recolor); done when the picture has loaded
// one color of the file printed in two: nobody can tell which part is which, the picture stays (as dye.py)
const unbroken = (id) => String(id ?? "").replace(/-/g, "\u2011");      // a slot id inside a sentence stays on one line
const recolClear = (m) => new Set(m.map(([, a]) => a.toUpperCase())).size === new Set(m.map(([, a, b]) => (a + b).toUpperCase())).size;
const recolAttr = (m) => m?.length && recolClear(m) ? ` data-recol="${esc(JSON.stringify(m))}"` : "";
document.addEventListener("load", (e) => { if (e.target.dataset?.recol) dye(e.target); }, true);
function dye(im) {
  const done = () => im.removeAttribute("data-recol");
  try {
    const rgb = (c) => [1, 3, 5].map((i) => parseInt(c.slice(i, i + 2), 16));
    const C = JSON.parse(im.dataset.recol).map(([, a, b]) => {
      const f = rgb(a).map((v) => Math.max(v, 26)), t = rgb(b).map((v) => Math.max(v, 30));      // black keeps some light and shade
      return { f, t, q: f[0] ** 2 + f[1] ** 2 + f[2] ** 2, same: a.toUpperCase() === b.toUpperCase(), n: 0, hist: new Uint32Array(256) };
    });
    const w = im.naturalWidth, h = im.naturalHeight; if (!w || !h || !C.some((c) => !c.same)) return done();
    const cv = Object.assign(document.createElement("canvas"), { width: w, height: h }), x = cv.getContext("2d");
    x.drawImage(im, 0, 0);
    const img = x.getImageData(0, 0, w, h), d = img.data, of = new Uint8Array(w * h), lit = new Float32Array(w * h);
    for (let i = 0, p = 0; i < d.length; i += 4, p++) {
      if (d[i + 3] < 8) continue;
      let best = 0, low = Infinity, light = 0;
      for (let k = 0; k < C.length; k++) {
        const { f, q } = C[k], s = (d[i] * f[0] + d[i + 1] * f[1] + d[i + 2] * f[2]) / q;
        const off = Math.abs(d[i] - s * f[0]) + Math.abs(d[i + 1] - s * f[1]) + Math.abs(d[i + 2] - s * f[2]) + 60 * Math.max(0, s - 1.15) + 60 * Math.max(0, 0.35 - s);
        if (off < low) { low = off; best = k; light = s; }
      }
      of[p] = best; lit[p] = light; C[best].n++; C[best].hist[Math.min(255, Math.round(light * 100))]++;
    }
    for (const c of C) { let n = 0, k = 0; for (; k < 255; k++) { n += c.hist[k]; if (n >= c.n * 0.9) break; } c.ref = Math.max(0.3, k / 100); }     // full light
    for (let i = 0, p = 0; i < d.length; i += 4, p++) {
      const c = C[of[p]]; if (d[i + 3] < 8 || c.same) continue;
      const v = lit[p] / c.ref, shine = Math.max(0, Math.min(1, v - 1)) * 90;
      for (let j = 0; j < 3; j++) d[i + j] = c.t[j] * Math.min(v, 1) + shine;
    }
    x.putImageData(img, 0, 0); done(); im.src = cv.toDataURL();
  } catch (e) { done(); }      // the picture as it was sliced
}
// the picture of a print with the "3D" switch: the print turns in 3D instead (viewer3d). st keeps the switch and the
// viewer while a card is drawn again; bind3d again with another url (plate) loads that one
// m: the colours really printed (recolAttr)
const shot3d = (alt, src, m) => `<div class="pshot">${src ? `<img data-shotimg${recolAttr(m)} src="${src}" alt="${esc(alt)}">` : ""}<div class="v3dhost" hidden></div>
  <button class="v3dbtn" data-v3d aria-pressed="false" aria-label="${esc(L("Show in 3D"))}">3D</button><span class="shotnone" aria-hidden="true">${icon("file")}</span></div>`;
// no picture in the print file: a quiet symbol instead of an empty field
document.addEventListener("error", (e) => { if (e.target.matches?.("[data-shotimg]")) e.target.hidden = true; }, true);
function bind3d(shot, st, url, m) {
  st.v3dCols = m;
  const host = shot.querySelector(".v3dhost"), btn = shot.querySelector("[data-v3d]");
  if (st.v3dEl && st.v3dEl !== host) host.replaceWith(st.v3dEl);
  const show = () => {
    const h = st.v3dEl || host;
    shot.classList.toggle("is3d", !!st.d3); btn.setAttribute("aria-pressed", String(!!st.d3)); h.hidden = !st.d3;
    if (!st.d3) return;
    if (!st.v3d) { st.v3d = viewer3d(h); st.v3dEl = h; }
    st.v3d.colors(st.v3dCols);
    if (st.v3dUrl !== url) { st.v3dUrl = url; st.v3d.load(url); }
  };
  btn.onclick = (e) => { e.stopPropagation(); st.d3 = !st.d3; show(); };
  show();
}
var reprintAms = null;     // RM: set while a "Print again" dialog is open, called when the AMS changed
// material cost of one print of a file, estimated: per filament the spool it would print from (its price), else the
// product of the file (own spools, then the line price). Returns {cost, all} or null when no price is known at all
function fileCost(fils, spoolFor = () => null) {
  let cost = 0, known = 0;
  const perG = (sp) => spoolPrice(sp) != null ? spoolPrice(sp) / (sp.weight_g || sp.net_g || FULL_G) : null;
  for (const fe of fils || []) {
    let pg = null;
    const sp = spoolFor(fe); if (sp) pg = perG(sp);
    if (pg == null) {
      const prod = fe.product_id ? (products || []).find((x) => x.id === fe.product_id) : qFileProduct(fe);
      if (prod) {
        const own = spoolsOf(prod.id).find((x) => spoolPrice(x) != null);
        pg = own ? perG(own) : prod.line_price != null ? prod.line_price / (prod.net_g || FULL_G) : null;
      }
    }
    if (pg == null && fe.cost_kg > 0) pg = fe.cost_kg / 1000;      // the price set in the slicer, as "Check 3MF" does
    if (pg != null) { cost += pg * (fe.grams || 0); known++; }
  }
  return known ? { cost, all: known === (fils || []).length } : null;
}
const costTile = (arc, plate, spoolFor) => {
  const was = arc?.plates?.find((x) => x.plate === plate?.plate)?.cost, fils = plate?.filaments;
  if (was != null) return detTile(L("Costs"), money(was), { foot: esc(L("Last print")), cls: "costtile" });
  const e = fileCost(fils, spoolFor);
  return detTile(L("Costs"), e ? "≈ " + money(e.cost) : "–", { foot: e ? esc(e.all ? L("Estimate") : L("Estimate, not every price known")) : "", cls: "costtile" });
};
// true when the file was used (started, queued, downloaded), nothing when the window was cancelled
async function printAgain(sha, pre = {}) {
  let plan; try { plan = await api(`api/archive/${sha}/plan`); } catch (e) { toast(tr(e.message)); return; }
  plan.printers.forEach((x) => { if (/^Sliced for a [\d. /]+ mm nozzle$/.test(x.why)) x.why = x.why.replace(/\./g, DEC()); });
  const can = plan.printers.filter((p) => !p.why), plates = plan.plates || [];
  const st = { printer: (can.find((p) => p.id === pre.printerId) || can.find((p) => p.name === pre.printer) || can[0])?.id || "", plate: plates.some((x) => x.plate === pre.plate) ? pre.plate : plates[0]?.plate,
    slots: {}, level: "auto", flow: "auto", lapse: false, empty: false, manual: new Set(), last: {} };
  const name = fileStem(plan.name);
  let closed = false;
  // as the print card of the history: the picture (or 3D) big on the left, the info on the right
  const pr = ask(`<div class="reprint">${shot3d(name, "")}<div class="rpinfo"><div data-rpbody></div><p class="sub dnote" data-rpmsg role="status" hidden></p></div></div>`,
    { block: true, title: name, ok: L("Start print"), cls: "reprintdlg", extra: [{ label: L("Download"), value: "dl" }, ...(pre.queue ? [] : [{ label: L("Add to queue"), value: "q" }]),
      { label: L("Remove"), value: "rm", danger: true, hidden: !!pre.queue }], before: () => send() });
  const dlg = [...document.querySelectorAll(".reprintdlg")].pop(), body = dlg.querySelector("[data-rpbody]"), okBtn = dlg.querySelector("[data-dok]");
  // the title: a tap renames the file (in the archive, the queue and on the printer), as the name of a running print
  renameHead(dlg, sha, () => plan.name, (v) => { plan.name = v; });
  const pl = () => plates.find((x) => x.plate === st.plate), prn = () => plan.printers.find((x) => x.id === st.printer && !x.why);   // WZ: a printer without advanced control can be chosen, it then shows advancedMissingCard
  // the printer is printing: the queue is what helps now, so its button is the main one
  const toQueue = (on) => { dlg.classList.toggle("rpqueue", on); [...dlg.querySelectorAll("[data-dx]")].find((b) => b.textContent === L("Add to queue"))?.classList.toggle("primary", on); };
  const ready = () => { okBtn.disabled = st.busy || !prn() || !st.empty || (pl()?.filaments || []).some((fe) => st.slots[fe.id] === "" || st.slots[fe.id] == null); };
  const slotOf = (p, gid) => p?.slots.find((x) => String(x.gid) === String(gid));
  // ARC-2: the same material as the server takes it (archive._same_type): PLA fits PLA Matte, PLA Matte not PLA Silk
  const sameType = (a, b) => { const x = String(a || "").toUpperCase().replace(/-/g, " ").split(/\s+/).filter(Boolean), y = String(b || "").toUpperCase().replace(/-/g, " ").split(/\s+/).filter(Boolean);
    return !!(x.length && y.length && x[0] === y[0] && (x.length === 1 || y.length === 1 || x.join(" ") === y.join(" "))); };
  // another material altogether: its temperatures are fixed in the file, so it cannot be chosen (archive.wrong_material)
  const wrongMat = (fe, s) => { const w = (x) => String(x || "").toUpperCase().split(/[-\s]+/).filter(Boolean)[0]; return !!s && !!w(fe.type) && !!w(s.type) && w(fe.type) !== w(s.type); };
  const slotOpts = (p, fe) => {
    const opt = (s, off) => `<option value="${s.gid}"${off ? " disabled" : String(st.slots[fe.id]) === String(s.gid) ? " selected" : ""}>${esc(traySlot(s.name, p.id))} · ${esc(slotName(p, s))}${!off && !sameType(fe.type, s.type) ? " – " + esc(L("other material")) : ""}</option>`;
    const no = p.slots.filter((s) => wrongMat(fe, s));
    return p.slots.filter((s) => !no.includes(s)).map((s) => opt(s)).join("") + (no.length ? `<optgroup label="${esc(L("Other material: slice again in Bambu Studio"))}">${no.map((s) => opt(s, true)).join("")}</optgroup>` : "");
  };
  // RM: the default slot of each filament: (a) the spool of the last print of this file, when it is in this printer's
  // AMS; (b) else a loaded slot of the same material with the closest color (CIEDE2000), one with the product used last
  // time first; (c) only within RP_TOL – a clearly other color stays open (with a hint where a fitting spool lies).
  // One slot per color: a slot already given to another color only when no other close one is left
  const RP_TOL = 15, labOf = (c) => /^#?[0-9a-f]{6}/i.test(c || "") ? rgb2lab(hex2rgb(c)) : null;
  const dist = (a, b) => { const x = labOf(a), y = labOf(b); return x && y ? dE00(x, y) : 99; };
  const traySpool = (p, s) => (overview?.ams || []).find((t) => t.printer === p.id && t.name === s.name)?.spool || null;
  const lastOf = (fils) => {      // the spool each filament had in the last print: same material, closest color and amount
    const rows = (plan.last || {})[st.plate] || Object.values(plan.last || {}).flat(), out = {};      // this plate, else any plate of the file
    for (const fe of fils) {
      let best = null;
      for (const r of rows) {
        const d = sameType(fe.type, r.line) ? dist(fe.color, r.hex) : 99;
        const sc = d + 10 * Math.abs(fe.grams - r.grams) / Math.max(fe.grams, r.grams, 1);
        if (d <= 25 && (!best || sc < best[0])) best = [sc, r];
      }
      if (best) out[fe.id] = best[1];
    }
    return out;
  };
  const autoPick = (p, fils) => {
    const out = {}, why = {}, last = lastOf(fils), taken = new Map(), pairs = [];
    // RM-6: never printed with it: the product the file names (Bambu filament id + color, from the plan) stands in for last time
    for (const fe of fils) if (!last[fe.id] && fe.product_id) last[fe.id] = { product_id: fe.product_id, spool_id: null };
    // 1.4: a replacement color chosen in "Check 3MF" or the queue: its spool's slot, whatever the color of the file
    for (const fe of fils) if ((pre.prefer || {})[fe.id]) last[fe.id] = { product_id: +pre.prefer[fe.id], spool_id: null };
    const slots = (p?.slots || []).map((s) => ({ ...s, sp: traySpool(p, s) }));
    for (const fe of fils) {
      const pp = +(pre.prefer || {})[fe.id], s = pp && slots.find((x) => x.sp?.product_id === pp && !taken.has(x.gid));
      if (s) { out[fe.id] = s.gid; why[fe.id] = "pick"; taken.set(s.gid, fe.color); }
    }
    for (const fe of fils) {
      if (fe.id in out) continue;
      const s = last[fe.id] && slots.find((x) => x.sp?.id === last[fe.id].spool_id);
      if (s) { out[fe.id] = s.gid; why[fe.id] = "last"; if (!taken.has(s.gid)) taken.set(s.gid, fe.color); }
    }
    for (const fe of fils) if (!(fe.id in out)) for (const s of slots) {
      const d = sameType(fe.type, s.type) ? dist(fe.color, s.color) : 99;
      if (d <= RP_TOL) pairs.push([(last[fe.id] && s.sp && s.sp.product_id === last[fe.id].product_id ? -1 : d) + (s.sp ? 0 : 0.01)    // a tie: the slot with a known spool
        - (fe.fid && s.fid === fe.fid ? 0.5 : 0), fe, s]);      // and the same filament line as in the file
    }
    pairs.sort((a, b) => a[0] - b[0]);
    for (const pass of [0, 1]) for (const [, fe, s] of pairs) {
      if (fe.id in out || pass === 0 && taken.has(s.gid) && dist(taken.get(s.gid), fe.color) > 3) continue;
      out[fe.id] = s.gid; why[fe.id] = "color"; if (!taken.has(s.gid)) taken.set(s.gid, fe.color);
    }
    return { out, why, last };
  };
  // not in the AMS: a spool of it in the storage or in another printer's AMS (the one of last time first, then the same
  // product, then the closest color)
  const inStore = (fe, lt) => allSpools().filter((sp) => (sp.ams_slot ? sp.printer_id && sp.printer_id !== st.printer : sp.slot_id) && sp.status !== "empty" && sameType(fe.type, sp.line))
    .map((sp) => ({ sp, d: lt && sp.id === lt.spool_id ? -2 : lt && sp.product_id === lt.product_id ? -1 : dist(fe.color, sp.hex) }))
    .filter((x) => x.d <= RP_TOL).sort((a, b) => a.d - b.d)[0]?.sp;
  // is the filament in the chosen slot enough? The same rule as while printing (main._job_view); nothing when it is
  const rpLeft = (fe) => {
    const p = prn(), fils = pl()?.filaments || [], s = p && slotOf(p, st.slots[fe.id]); if (!s || s.have_g === undefined) return "";
    const on = (gid) => fils.filter((x) => String(st.slots[x.id]) === String(gid)), needs = (gid) => on(gid).reduce((n, x) => n + (x.grams || 0), 0);
    if (on(s.gid)[0] !== fe) return "";      // several filaments from one slot: said once
    if (s.have_g == null) return `<p class="sub rphint rpleft">${esc(L("Remaining amount unknown"))}</p>`;
    const need = needs(s.gid), state = (g) => g >= need * (1 + (SET().tight_pct ?? 15) / 100) + 5 ? "" : g + (s.slack || 0) >= need ? "tight" : "short";
    if (!state(s.have_g)) return "";
    const left = s.low ? L("spool almost empty") : L(s.weighed ? "{0} left on the spool (weighed)" : "approx. {0} left on the spool", fmtW(s.have_g));
    const more = (s.same || []).map((g) => slotOf(p, g)).filter((o) => o?.have_g > needs(o.gid));      // the AMS goes on with the same filament there
    const how = state(s.have_g + more.reduce((n, o) => n + o.have_g - needs(o.gid), 0)), names = more.map((o) => traySlot(o.name, p.id)).join(", "), then = names ? ` · ${L("then {0}", names)}` : "";
    if (!how) return `<p class="sub rphint rpleft">${esc(left + then)}</p>`;
    const cur = traySpool(p, s), spare = cur && allSpools().find((x) => x.product_id === cur.product_id && x.id !== cur.id && x.in_cabinet && x.status === "stored");
    return `<p class="rphint rpleft warnc"><span>⚠︎ ${esc(L(how === "tight" ? "Tight: {0}" : s.weighed ? "Not enough: {0}" : "Probably not enough: {0}", left) + then)}</span>${s.low && how === "tight"
      ? `<span class="sub rpalt">${esc(L("The AMS measures only roughly here. Weigh the spool to be sure."))}</span>` : ""}${spare
      ? `<span class="sub rpalt">${esc(L("Spare:"))} <span class="nobr">${esc(spare.slot_id)}</span></span>` : ""}</p>`;
  };
  const rpHint = (fe) => rpPlace(fe) + rpLeft(fe);
  const rpPlace = (fe) => {
    if (st.slots[fe.id] !== "") return st.why?.[fe.id] === "last" && String(st.auto?.[fe.id]) === String(st.slots[fe.id]) ? `<p class="sub rphint">${esc(L("Same spool as last time"))}</p>` : "";
    const lt = st.last[fe.id], sp = inStore(fe, lt);
    const listed = !sp && lt?.product_id && (insights?.shopping?.noted || []).some((x) => x.id === lt.product_id);
    return `<p class="rphint warnc"><span>⚠︎ ${esc(L("Not in the AMS"))} · ${esc(!sp ? L("Not in stock.") : sp.ams_slot ? L("{0} is in {1} – put it into the AMS of this printer.", `${sp.line} ${cname(sp)}`, amsWhere(sp))
      : L("{0} lies in {1} – put it into the AMS.", `${sp.line} ${cname(sp)}`, unbroken(sp.slot_id)))}</span>${prn()?.slots?.length ? `<span class="sub rpalt">${esc(prn().slots.some((s) => !wrongMat(fe, s)) ? L("Or choose another filament from the AMS.")
        : L("The AMS only holds other materials. They need slicing again in Bambu Studio."))}</span>` : ""}${listed
      ? `<span class="sub">${esc(L("It is on your shopping list."))}</span>` : !sp && lt?.product_id ? ` <button class="small" data-rpshop="${lt.product_id}">${esc(L("Put on the shopping list"))}</button>` : ""}</p>`;
  };
  const rpSpool = (fe) => { const p = prn(), s = p && slotOf(p, st.slots[fe.id]); return s ? traySpool(p, s) : null; };   // the spool a filament prints from
  const msg = dlg.querySelector("[data-rpmsg]"), say = (t, err) => { msg.textContent = t || ""; msg.hidden = !t; msg.className = err ? "msg err" : "sub dnote"; msg.setAttribute("role", err ? "alert" : "status"); };
  // ARC-3: sent while the dialog stays open; a failure stays in it with everything chosen, for another try
  const send = async () => {
    const p = prn(), fils = pl()?.filaments || [], other = [], twice = new Map();
    for (const fe of fils) {
      const s = slotOf(p, st.slots[fe.id]); if (!s) continue;
      if (!sameType(fe.type, s.type)) other.push(`${fe.type} → ${traySlot(s.name, p.id)} (${s.type})`);
      twice.set(s.gid, [...(twice.get(s.gid) || []), fe]);
    }
    const shared = [...twice].filter(([, fs]) => new Set(fs.map((fe) => fe.color)).size > 1).map(([gid]) => traySlot(slotOf(p, gid).name, p.id));
    if (other.length || shared.length) {
      const sep = ", ", oth = other.join(sep), shr = shared.join(sep);
      const t = [other.length ? L("Another material than the print file asks for: {0}.", oth) : "",
        shared.length ? L("Several colors print from one slot: {0}.", shr) : ""].filter(Boolean).join(" ");
      if (!await askConfirm(t, { title: L("Start the print anyway?"), ok: L("Start print"), warn: true })) return false;
    }
    st.busy = true; say(L("Sending the file to the printer …"));
    try {
      await api(`api/archive/${sha}/print`, { method: "POST", body: { printer: st.printer, plate: st.plate, slots: st.slots, bed_leveling: st.level, flow: st.flow, timelapse: st.lapse, force: other.length > 0, queue: pre.queue ?? null } });
    } catch (e) {
      st.busy = false; say(tr(e.message), true); ready();
      if (closed) toast(tr(e.message), null, 10000);
      return false;
    }
    st.busy = false; say("");
    if (pre.queue != null) loadQueue();
    if (closed) { toast(L("Print started")); loadArchive(); }
    return true;
  };
  // the filament of the file and the one it is printed with, by name: "PLA Matte Black" (an unknown one by its color family)
  const hueName = (c) => { const h = /^#?([0-9a-f]{6})/i.exec(c || ""); return h ? famName(tidyFam(tidyHue("#" + h[1], ""))) : ""; };
  const fileName = (fe) => fe.name ? `${fe.name.line} ${cname(fe.name)}` : `${fe.type} ${hueName(fe.color)}`.trim();
  const slotName = (p, s) => { const sp = traySpool(p, s); return sp ? `${sp.line} ${cname(sp)}` : `${String(s.label || s.type).replace(/^Bambu /, "")} ${hueName(s.color)}`.trim(); };
  const rpWhat = (fe) => {
    const p = prn(), s = p && slotOf(p, st.slots[fe.id]), sp = s && traySpool(p, s), dot = sp ? sw({ ...sp, is_refill: 0 }) : sw(s ? s.color : fe.color), g = `<span class="sub rpg">${esc(gkg(fe.grams))}</span>`;
    const one = (swatch, name, label, cls) => `<span class="rpone ${cls}">${swatch}<span class="rpname">${label ? `<small>${esc(label)}</small>` : ""}<b>${esc(name)}</b></span></span>`;
    const same = !s || (fe.product_id && sp?.product_id ? fe.product_id === sp.product_id : sameType(fe.type, s.type) && dist(fe.color, s.color) <= RP_TOL);
    if (same) return one(dot, s ? slotName(p, s) : fileName(fe), "", "") + g;
    return one(sw(fe.color), fileName(fe), L("In the file"), "rpfrom") + `<span class="rparrow" aria-hidden="true">→</span>` + one(dot, slotName(p, s), L("Replaced by"), "rpto") + g;
  };
  // the picture, or the print in 3D, of the chosen plate
  const shot = dlg.querySelector(".pshot");
  shot.insertAdjacentHTML("afterbegin", `<img data-shotimg alt="${esc(name)}">`);
  { const im = shot.querySelector("[data-shotimg]"); im.onerror = () => { im.hidden = true; }; im.onload = () => { im.hidden = false; }; }      // ARC-11
  // in the colours of the chosen slots
  let shown = "";
  const drawShot = () => {
    const hex = (c) => { const m = /^#?([0-9a-f]{6})/i.exec(c || ""); return m ? "#" + m[1].toUpperCase() : ""; };      // slots report it without # or with the opacity
    const m = (pl()?.filaments || []).map((fe) => [fe.id, hex(fe.color), hex(slotOf(prn(), st.slots[fe.id])?.color) || hex(fe.color)]).filter((x) => x[1]);
    const other = m.some((x) => x[1] !== x[2]) ? m : null, key = JSON.stringify([st.plate, other]);
    if (key === shown) return;
    shown = key;
    const im = shot.querySelector("[data-shotimg]");
    if (other && recolClear(other)) im.dataset.recol = JSON.stringify(other); else im.removeAttribute("data-recol");
    im.src = `api/archive/${sha}/thumb?plate=${st.plate}&big=1`;
    bind3d(shot, st, `api/archive/${sha}/toolpath?plate=${st.plate}`, other);
  };
  const draw = () => {
    const p = prn(), plate = pl(), auto = autoPick(p, plate?.filaments || []);
    st.auto = auto.out; st.why = auto.why; st.last = auto.last;
    for (const fe of plate?.filaments || []) {
      if (!(fe.id in st.slots)) st.slots[fe.id] = auto.out[fe.id] ?? "";
      if (p && wrongMat(fe, slotOf(p, st.slots[fe.id]))) { st.slots[fe.id] = ""; st.manual.delete(fe.id); }      // also when the spool in the chosen slot was changed
    }
    drawShot();
    // ARC-4: the reason of the printer the file was sliced for, not of the first one
    const fit = plan.printers.find((x) => x.why !== "Sliced for another printer model") || plan.printers[0];
    const why = !plan.printers.length ? L("No printer is set up.") : !p ? tr(fit.why) : "";
    // the archived file: cost of its last print, how often and when (from the archive list, when it is loaded)
    const arc = (arcData?.files || []).find((x) => x.sha === sha);
    // printers that decide themselves whether to calibrate again: "Auto", as in Bambu Studio
    const calMode = (k, label) => sel(label, `<select data-rp="${k}" aria-label="${esc(label)}">${[["auto", L("Auto")], ["on", L("On")], ["off", L("Off")]].map(([v, t]) =>
      `<option value="${v}"${st[k] === v ? " selected" : ""}>${esc(t)}</option>`).join("")}</select>`);
    const sel = (label, html) => `<div class="drow rpsel"><dt>${label}</dt><dd>${html}</dd></div>`;
    // AR-HOOK advanced control: the printer cannot print yet (e.g. advanced control / developer mode missing).
    // advancedMissingCard(printer, ctx) – from the advanced-control guide, when it exists – may return its own card
    // (HTML) for that printer; without it (or when it gives "") the reason stays a note as before. Start print stays off.
    toQueue(!p && !pre.queue && fit?.why === "Not while the printer is printing");
    const blocked = !p && plan.printers.length ? plan.printers.find((x) => x.id === st.printer) || fit : null;
    const adv = blocked && typeof advancedMissingCard === "function" ? advancedMissingCard(blocked, { sha, plan, dlg, okBtn }) || "" : "";
    body.innerHTML = `<p class="sub rpline">${esc([String(plan.model || "").replace(/^Bambu Lab /, ""), nozLabel(plan.nozzles), arc?.prints ? Lp(arc.prints, "printed once", "printed {0} times") : "", arc?.last ? dateShort(arc.last) : ""].filter(Boolean).join(" · "))}</p>
      ${detTiles(detTile(L("Usage"), plate ? gkg(plate.grams) : "–", { foot: plate?.minutes ? esc(fmtMin(plate.minutes)) : "" }),
        costTile(arc, plate, rpSpool))}
      ${detList([
        plan.printers.length > 1 ? sel(L("Printer"), `<select data-rp="printer" aria-label="${esc(L("Printer"))}">${plan.printers.map((x) => `<option value="${esc(x.id)}"${x.why && !advBlocked(x) ? " disabled" : ""}${x.id === (st.printer || fit.id) ? " selected" : ""}>${esc(x.name)}${x.why && !advBlocked(x) && x.id !== (st.printer || fit.id) ? " – " + esc(tr(x.why)) : ""}</option>`).join("")}</select>`)
          : plan.printers.length ? detRow(L("Printer"), esc(plan.printers[0].name)) : "",
        plates.length > 1 ? sel(L("Plate"), `<select data-rp="plate" aria-label="${esc(L("Plate"))}">${plates.map((x) => `<option value="${x.plate}"${x.plate === st.plate ? " selected" : ""}>${esc(L("Plate {0}", x.plate))} · ${esc(gkg(x.grams))}</option>`).join("")}</select>`) : "",
        markRow(sha, arc || markOf(sha)), designRows(plan.design),
      ])}
      ${!why && plan.model && !p.model ? `<p class="sub dnote">${esc(L("PixxelSpool does not know the model of this printer: check that the file was sliced for it."))}</p>` : ""}
      ${why ? adv || `<p class="sub dnote">${esc(why)}${fit?.why === "Not while the printer is printing" && !pre.queue ? ". " + esc(L("In the queue it is up as soon as the printer is free.")) : ""}${plan.printers.length ? "" : ` <a href="#" data-rpaddpr>${esc(L("Add printer"))}</a>`}</p>` : `<h4 class="rsec">${L("Filaments")}</h4>
      <dl class="dlist rpfils">${(plate?.filaments || []).map((fe) => `<div class="drow rpfil${st.slots[fe.id] === "" ? " rpmiss" : ""}" data-rpfil="${fe.id}"><dt data-rpwhat="${fe.id}">${rpWhat(fe)}</dt><dd>
        <select data-rpslot="${fe.id}" aria-label="${esc(L("Slot"))}"><option value="">${L("Choose slot")}</option>${slotOpts(p, fe)}</select></dd>${rpHint(fe)}</div>`).join("")}</dl>
      ${detList([
        ...(p.auto ? [calMode("level", L("Bed leveling")), calMode("flow", L("Flow dynamics"))]
          : [`<div class="drow tglrow"><label class="tgl"><input type="checkbox" role="switch" data-rp="level"${st.level !== "off" ? " checked" : ""} aria-label="${esc(L("Bed leveling"))}"><span class="tglui" aria-hidden="true"></span>${L("Bed leveling")}</label></div>`]),
        `<div class="drow tglrow"><label class="tgl"><input type="checkbox" role="switch" data-rp="lapse"${st.lapse ? " checked" : ""} aria-label="${esc(L("Timelapse"))}"><span class="tglui" aria-hidden="true"></span>${L("Timelapse")}</label></div>`,
      ])}
      <label class="check rpempty"><input type="checkbox" data-rp="empty"${st.empty ? " checked" : ""}> ${L("The build plate is empty")}</label>`}`;
    ready();
  };
  body.onclick = async (e) => {      // RM: "Put on the shopping list" of a filament that is not in stock
    if (e.target.closest("[data-rpaddpr]")) {      // no printer yet: the dialog closes, the printer form opens
      e.preventDefault(); dlg.querySelector("[data-dc]")?.click();
      if (typeof closePrintSheet === "function") closePrintSheet();
      openOpt("bambutool"); $("#bbAdd").click(); return;
    }
    const b = e.target.closest("[data-rpshop]"); if (!b) return;
    b.disabled = true;
    try { insights = await api("api/shoplist", { method: "POST", body: { product_id: +b.dataset.rpshop, on: true } }); drawInsights(); toast(L("On the shopping list"));
      b.replaceWith(Object.assign(document.createElement("span"), { className: "sub", textContent: L("It is on your shopping list.") })); }
    catch (err) { b.disabled = false; toast(tr(err.message)); }
  };
  body.onchange = (e) => {
    const t = e.target, k = t.dataset.rp;
    if (k === "printer") { st.printer = t.value; st.level = st.flow = "auto"; st.slots = {}; st.manual.clear(); return draw(); }
    if (k === "plate") { st.plate = +t.value; st.slots = {}; st.manual.clear(); return draw(); }
    if (k === "level" || k === "flow") st[k] = t.type === "checkbox" ? t.checked ? "on" : "off" : t.value; else if (k === "lapse") st.lapse = t.checked; else if (k === "empty") st.empty = t.checked;
    else if (t.dataset.rpslot) {
      const id = t.dataset.rpslot;
      st.slots[id] = t.value === "" ? "" : +t.value; st.manual.add(+id); drawShot();
      for (const x of pl()?.filaments || []) {      // all of them: what is left counts for every filament from a slot
        const r = body.querySelector(`[data-rpfil="${x.id}"]`); if (!r) continue;
        r.querySelectorAll(".rphint").forEach((h) => h.remove()); r.classList.toggle("rpmiss", st.slots[x.id] === ""); r.insertAdjacentHTML("beforeend", rpHint(x));
        r.querySelector("[data-rpwhat]").innerHTML = rpWhat(x);
      }
      body.querySelector(".costtile")?.insertAdjacentHTML("afterend", costTile((arcData?.files || []).find((x) => x.sha === sha), pl(), rpSpool));      // the estimate follows the chosen spool
      body.querySelector(".costtile")?.remove();
    }
    ready();
  };
  draw();
  // RM: the AMS changed (overview refresh): the slots again, the filaments not chosen by hand mapped anew
  const rpSig = () => JSON.stringify([plan.printers, (overview?.ams || []).map((t) => [t.printer, t.name, t.spool?.id])]);
  let sig = rpSig();
  const onAms = reprintAms = async () => {
    if (closed || st.busy) return;
    let np; try { np = await api(`api/archive/${sha}/plan`); } catch (e) { return; }
    if (closed || st.busy) return;
    plan.printers = np.printers; plan.last = np.last;
    const now = rpSig(); if (now === sig) return; sig = now;
    for (const k of Object.keys(st.slots)) if (!st.manual.has(+k) || !slotOf(prn(), st.slots[k])) { delete st.slots[k]; st.manual.delete(+k); }
    draw();
  };
  const v = await pr; closed = true;
  if (reprintAms === onAms) reprintAms = null;
  st.v3d?.dispose();
  if (v === "dl") { downloadArchived(sha); return true; }
  if (v === "q") return queueAdd({ ...plan, sha }, { plate: st.plate, prefer: { ...pre.prefer,      // the filaments chosen by hand stay chosen
    ...Object.fromEntries([...st.manual].map((id) => [id, traySpool(prn(), slotOf(prn(), st.slots[id]) || {})?.product_id]).filter((x) => x[1])) } });
  if (v === "rm") return removeArchived(sha, name);
  if (v !== true) return st.busy;      // closed while the file is on its way to the printer: it is used
  toast(L("Print started")); loadArchive();
  return true;
}
