// A small studio: spools and AMS units as on a product photo, in the colors that are really in them (WebGL2, one picture
// at a time, kept until something changes). Used by the page of one spool on the phone (spoolpage.js); without WebGL2
// that page draws its flat pictures instead.
const STUDIO_CAM = {      // what the camera looks at, from where, and the shape of the picture (height / width)
  ams: { t: [0, 1.14, 0], yaw: 0, pitch: .3, dist: 17, f: 3.42, ar: .64 }, ht: { t: [0, 1.12, 0], yaw: -.42, pitch: .28, dist: 17, f: 5.8, ar: 1.12 },
  lite: { t: [0, 2.24, 0], yaw: -.3, pitch: .13, dist: 18, f: 3.1, ar: .92 }, ext: { t: [0, 1.28, 0], yaw: -.5, pitch: .16, dist: 15, f: 5.2, ar: 1.12 },
  roll: { t: [0, .96, 0], yaw: -.6, pitch: .2, dist: 13, f: 5.1, ar: 1 } };
const STUDIO_KIND = { ams: 0, pro: 1, ht: 2, lite: 3, ext: 4, roll: 5 };
const studioCam = (kind) => STUDIO_CAM[kind === "pro" ? "ams" : kind];
// where a slot's spool has its middle
const studioAt = (kind, i) => kind === "ams" || kind === "pro" ? [-1.41 + i * .94, 1.2, 0] : kind === "lite" ? [i < 2 ? -1.32 : 1.32, i === 0 || i === 3 ? 3.5 : 1.22, .3] : kind === "ext" ? [0, 1.45, .2] : [0, kind === "ht" ? 1.2 : 1, 0];
function studioBasis(c) {
  const cy = Math.cos(c.yaw), sy = Math.sin(c.yaw), cp = Math.cos(c.pitch), sp = Math.sin(c.pitch);
  return { ro: [c.t[0] + c.dist * sy * cp, c.t[1] + c.dist * sp, c.t[2] + c.dist * cy * cp], r: [cy, 0, -sy], u: [-sy * sp, cp, -cy * sp], f: [-sy * cp, -sp, -cy * cp] };
}
// a point of the scene in the picture, both in parts of its width
function studioSee(kind, p) {
  const c = studioCam(kind), b = studioBasis(c), v = p.map((x, i) => x - b.ro[i]), dot = (a) => a[0] * v[0] + a[1] * v[1] + a[2] * v[2], z = dot(b.f);
  return { x: .5 + dot(b.r) / z * c.f, y: c.ar / 2 - dot(b.u) / z * c.f, k: c.f / z };
}
const STUDIO_FS = `#version 300 es
precision highp float; out vec4 o;
uniform vec2 res; uniform int kind; uniform vec3 ro, cr, cu, cf; uniform float foc, lid, dark, spin;
uniform vec4 colA[4]; uniform vec4 colB[4]; uniform float drop[4];   // colA.w: how full (below 0: no spool), colB.w: 1 = two colors
int gi; vec3 gq; bool walk = false;
float box(vec3 p, vec3 b, float r) { vec3 q = abs(p) - b + r; return length(max(q, 0.)) + min(max(q.x, max(q.y, q.z)), 0.) - r; }
float cyl(vec3 p, float r, float h, float e) { vec2 d = vec2(length(p.yz) - r, abs(p.x) - h) + e; return min(max(d.x, d.y), 0.) + length(max(d, 0.)) - e; }
vec2 mn(vec2 a, vec2 b) { return a.x < b.x ? a : b; }
float rf(int i) { return .5 + .42 * sqrt(clamp(colA[i].w, 0., 1.)); }
vec2 spool(vec3 q, int i) {      // its axis along x
  float r = length(q.yz), a = atan(q.z, q.y) + spin, ax = abs(q.x);
  float fl = max(cyl(vec3(ax - .335, q.yz), 1., .03, .02), .27 - r);
  if (r > .5 && r < .95) {      // many small holes, ring by ring
    float k = clamp(floor((r - .575) / .083 + .5), 0., 4.), rr = .575 + k * .083, n = floor(6.2831853 * rr / .092), w = 6.2831853 / n, b = mod(a + mod(k, 2.) * w * .5, w) - w * .5;
    fl = max(fl, .029 - length(vec2(r - rr, b * rr)));
  }
  float lip = length(vec2(r - .985, ax - .345)) - .03, hub = max(max(.27 - r, r - .47), ax - .358);
  vec2 d = vec2(min(min(fl, lip), hub), 2.);
  if (colA[i].w > .002) d = mn(d, vec2(max(cyl(q, rf(i), .31, .012), .3 - r), 3.));
  return d;
}
vec2 one(vec3 p, int i, bool face) {
  if (colA[i].w < 0.) return vec2(9., 0.);
  p.y -= drop[i]; vec3 q = face ? p.zyx : p; vec2 d = spool(q, i); return d;
}
vec2 map(vec3 p) {
  vec2 d = vec2(9., 0.);
  if (kind <= 2) {
    bool ht = kind == 2; float hw = ht ? .66 : 2.06, x = p.x; int i = 0;
    if (!ht) { i = int(clamp(floor(p.x / .94 + 2.), 0., 3.)); x = p.x - (-1.41 + float(i) * .94); }
    float b = box(p - vec3(0, .56, 0), vec3(hw, .56, 1.28), .2);
    float cav = box(vec3(x, p.y - 1.25, p.z), vec3(.415, .95, 1.09), .12);
    b = max(b, -cav);
    float seam = box(p - vec3(0, 1.1, 0), vec3(hw + .012, .035, 1.292), .035);
    d = vec2(b, 1.);
    d = mn(d, vec2(max(seam, -cav), 4.));
    vec3 g = vec3(x, p.y - .36, abs(p.z) - .5); d = mn(d, vec2(cyl(g, .11, .36, .03), 6.));      // the rollers a spool stands on
    vec2 s = one(vec3(x, p.y - 1.2, p.z), i, false); if (s.x < d.x) { d = s; gi = i; gq = vec3(x, p.y - 1.2 - drop[i], p.z); }
    float bb = box(p - vec3(0, 2.2, 0), vec3(2.12, 2.3, 1.34), 0.);
    if (walk && !ht) d.x = bb > .12 ? bb : min(d.x, min(abs(p.x), abs(abs(p.x) - .94)) + .09);      // the next bay is not known here: never step far into it
  } else if (kind == 3) {
    int i = p.x < 0. ? (p.y > 2.36 ? 0 : 1) : (p.y > 2.36 ? 3 : 2);
    vec3 c = vec3(i < 2 ? -1.32 : 1.32, i == 0 || i == 3 ? 3.5 : 1.22, .3), q = p - c;
    float st = box(p - vec3(0, 2.3, -.32), vec3(.27, 2.2, .2), .16);
    st = min(st, box(p - vec3(0, .1, -.25), vec3(1.45, .1, .72), .1));
    st = min(st, box(vec3(p.x, p.y - c.y, p.z + .32), vec3(1.42, .15, .13), .1));
    d = vec2(st, 5.);
    d = mn(d, vec2(cyl(q.zyx - vec3(-.1, 0, 0), .245, .5, .05), 6.));
    vec2 s = one(q, i, true); if (s.x < d.x) { d = s; gi = i; gq = (q - vec3(0, drop[i], 0)).zyx; }
    float bb = box(p - vec3(0, 3.2, 0), vec3(2.6, 3.4, 1.2), 0.); if (walk) d.x = bb > .12 ? bb : min(d.x, min(abs(p.x), abs(p.y - 2.36)) + .09);
  } else if (kind == 4) {
    vec3 q = p - vec3(0, 1.45, .2);
    float st = min(box(p - vec3(0, .8, -.36), vec3(.16, .8, .09), .07), box(p - vec3(0, .06, -.1), vec3(.62, .06, .52), .06));
    d = vec2(st, 5.); d = mn(d, vec2(cyl(q.zyx - vec3(-.06, 0, 0), .24, .52, .05), 6.));
    vec2 s = one(q, 0, true); if (s.x < d.x) { d = s; gi = 0; gq = (q - vec3(0, drop[0], 0)).zyx; }
  } else { vec3 q = p - vec3(0, 1., 0); d = one(q, 0, true); gi = 0; gq = (q - vec3(0, drop[0], 0)).zyx; }
  return d;
}
float lidd(vec3 p) { float hw = kind == 2 ? .62 : 2.02; return max(box(p - vec3(0, 1.2, 0), vec3(hw, 1.22, 1.25), .52), 1.12 - p.y); }
vec3 nrm(vec3 p) { vec2 e = vec2(.0012, -.0012); return normalize(e.xyy * map(p + e.xyy).x + e.yyx * map(p + e.yyx).x + e.yxy * map(p + e.yxy).x + e.xxx * map(p + e.xxx).x); }
vec3 lnrm(vec3 p) { vec2 e = vec2(.002, -.002); return normalize(e.xyy * lidd(p + e.xyy) + e.yyx * lidd(p + e.yyx) + e.yxy * lidd(p + e.yxy) + e.xxx * lidd(p + e.xxx)); }
float march(vec3 a, vec3 r, float t, float tm, out float id) {
  id = 0.; walk = true; vec2 h; for (int i = 0; i < 190; i++) { h = map(a + r * t); if (h.x < .0014) { id = h.y; break; } t += h.x * .8; if (t > tm) break; }
  walk = false; if (id < .5 && t < tm && h.x < .012) id = h.y; return id > .5 ? t : -1.;
}
float shade(vec3 p, vec3 l, float k) { float s = 1., t = .03; for (int i = 0; i < 30; i++) { float h = map(p + l * t).x; s = min(s, k * h / t); t += clamp(h, .03, .22); if (s < .01 || t > 5.) break; } s = clamp(s, 0., 1.); return s * s * (3. - 2. * s); }
float occ(vec3 p, vec3 n) { float a = 0., s = 1.; for (int i = 1; i <= 5; i++) { float h = .055 * float(i); a += (h - map(p + n * h).x) * s; s *= .78; } return clamp(1. - 1.75 * a, 0., 1.); }
float soft(vec2 p, vec2 b, float e) { vec2 q = smoothstep(b + e, b - e, abs(p)); return q.x * q.y; }
vec3 env(vec3 r) {      // the room: a large soft light above, a long one at the left, a narrow one at the right
  vec3 c = mix(vec3(.17), vec3(.62), smoothstep(-.5, 1., r.y));
  if (r.y > .05) c += 1.5 * soft(r.xz / r.y - vec2(-.25, .5), vec2(1.0, .42), .75);
  if (r.x < -.05) c += .95 * soft(r.yz / -r.x - vec2(.45, .55), vec2(.6, .4), .2);
  if (r.x > .05) c += .55 * soft(r.yz / r.x - vec2(.4, .3), vec2(.8, .14), .1);
  return c;
}
void main() {
  vec2 uv = (gl_FragCoord.xy - .5 * res) / res.x; vec3 rd = normalize(uv.x * cr + uv.y * cu + foc * cf);
  float id, tm = 26., t = march(ro, rd, 7., tm, id); vec4 c = vec4(0.);
  vec3 L = normalize(vec3(-.42, .95, .62));
  if (t > 0.) {
    vec3 p = ro + rd * t, n = nrm(p); map(p); int i = gi; vec3 q = gq, al = vec3(.5); float ro1 = .5, sp = .35;
    if (id < 1.5) { al = kind == 0 ? vec3(.052, .055, .063) : vec3(.018, .019, .022); al += dark * .014; sp = .42; if (p.y > .2 && abs(p.x) < (kind == 2 ? .6 : 2.) && p.z < 1.2 && n.y < .9 && p.y < 1.06 && abs(p.z) < 1.1) al *= .55; }
    else if (id < 2.5) { float r = length(q.yz); al = mix(vec3(.56, .57, .60), vec3(.40, .41, .44), dark); if (abs(q.x) > .29 && r > .5) al = mix(al, colA[i].rgb, .6 * smoothstep(rf(i) + .02, rf(i) - .02, r)); else if (r < .5) al *= .82; sp = .6; }
    else if (id < 3.5) {
      vec3 a = colA[i].rgb, b = colB[i].rgb; float r = length(q.yz);
      if (colB[i].w > .5) a = mix(a, b, smoothstep(.2, .8, .5 + .5 * sin(atan(q.z, q.y) * 1. + q.x * 1.6)));
      al = a; sp = .4;
      vec3 rx = abs(q.x) < .285 ? vec3(1, 0, 0) * cos(q.x * 6.2832 * 21.) * .34 : vec3(0, normalize(q.yz)) * cos(r * 6.2832 * 21.) * .3;
      if (kind >= 3) rx = rx.zyx;
      n = normalize(n + rx); al *= .93 + .07 * (abs(q.x) < .285 ? cos(q.x * 6.2832 * 21.) : cos(r * 6.2832 * 21.));
    }
    else if (id < 4.5) { al = kind == 0 ? vec3(.085, .09, .1) : vec3(.56, .57, .6); sp = kind == 0 ? .5 : .8; }
    else if (id < 5.5) { al = mix(vec3(.80, .81, .83), vec3(.62, .63, .65), dark); sp = .35; }
    else { al = vec3(.13, .135, .145); sp = .5; }
    float nl = max(dot(n, L), 0.), sh = nl > 0. ? shade(p + n * .004, L, 9.) : 0., ao = occ(p, n), up = .5 + .5 * n.y;
    float fr = pow(1. - max(dot(n, -rd), 0.), 5.); vec3 rf = reflect(rd, n);
    vec3 lit = al * (nl * sh * .78 + ao * (.34 + .26 * up) + .16 * ao * max(dot(n, normalize(vec3(.7, .15, .7))), 0.) + .08);
    lit += env(rf) * ao * mix(.035, .5, fr) * sp * (.45 + .55 * sh);
    lit += al * .22 * pow(max(dot(n, normalize(vec3(.3, .35, -.9))), 0.), 2.) * ao;
    c = vec4(lit, 1.);
  } else if (rd.y < 0.) {      // what it stands on is not drawn, only its shadow
    float g = -ro.y / rd.y; vec3 p = ro + rd * g;
    if (length(p.xz) < 6.) {
      float a = 0.; for (int i = 1; i < 9; i++) { float h = .09 * float(i); a += max(0., h - map(p + vec3(0, h, 0)).x) / h; }      // light from everywhere: a soft pool below it
      vec2 e = smoothstep(vec2(.5), vec2(.36), abs(uv * vec2(1., res.x / res.y))); c = vec4(0, 0, 0, clamp(pow(a / 8., 1.35) * .62, 0., .5) * e.x * smoothstep(.5, .44, abs(uv.y * res.x / res.y))); }
  }
  if (kind <= 2 && lid > .01) {      // the clear lid: hardly any color of its own, it lives from what it mirrors
    float l = 7.; bool hit = false; for (int i = 0; i < 70; i++) { float h = lidd(ro + rd * l); if (h < .0015) { hit = true; break; } l += h * .9; if (l > 24.) break; }
    if (hit && (t < 0. || l < t)) {
      vec3 p = ro + rd * l, n = lnrm(p); float fr = pow(1. - max(dot(n, -rd), 0.), 3.); vec3 e = env(reflect(rd, n));
      float glint = clamp((e.r - .62) / 1.7, 0., 1.), a = clamp(.075 + .62 * fr + .26 * glint, 0., .9) * lid; vec3 g = mix(mix(vec3(.50, .54, .60), vec3(.72, .76, .82), dark), vec3(1.), glint);
      g = mix(g, mix(vec3(.24, .26, .30), vec3(.62, .66, .72), dark), fr * .7 * (1. - glint));
      c = vec4(mix(c.rgb * c.a, g, a), c.a + a * (1. - c.a)); c.rgb = c.a > 0. ? c.rgb / c.a : c.rgb;
      if (c.a > 0.) c.rgb = clamp(c.rgb, 0., 1.);
    }
  }
  c.rgb = pow(clamp(c.rgb, 0., 1.), vec3(1. / 2.2)); o = vec4(c.rgb * c.a, c.a);
}`;
let studio;      // undefined = not tried yet, null = this device can't
const studioKept = new Map();
const studioCan = () => studio !== null && typeof WebGL2RenderingContext === "function";      // before it was tried: probably
function studioOpen() {
  if (studio === null || studio && !studio.gl.isContextLost()) return studio;
  studio = null;
  try {
    const cv = document.createElement("canvas"), gl = cv.getContext("webgl2", { alpha: true, premultipliedAlpha: true, antialias: false, preserveDrawingBuffer: true }); if (!gl) return null;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s)); return s; };
    const pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, "#version 300 es\nvoid main(){vec2 p=vec2(gl_VertexID%2*4-1,gl_VertexID/2*4-1);gl_Position=vec4(p,0,1);}")); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, STUDIO_FS));
    gl.linkProgram(pr); if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(pr));
    gl.useProgram(pr); gl.bindVertexArray(gl.createVertexArray());
    const at = {}; studio = { cv, gl, u: (n) => at[n] ??= gl.getUniformLocation(pr, n) };
  } catch (e) { console.warn("studio", e); }
  return studio;
}
const studioLin = (hex) => { const n = parseInt(String(hex || "").replace("#", "").slice(0, 6), 16); return (isNaN(n) ? [154, 154, 149] : [n >> 16, n >> 8 & 255, n & 255]).map((v) => Math.pow(v / 255, 2.2)); };
const studioDark = () => { const t = document.documentElement.dataset.theme; return t ? t === "dark" : matchMedia("(prefers-color-scheme: dark)").matches; };
// draws { kind, rolls: [{ hex, colors, pct } | null], drop, lid, spin } into a canvas w wide (its height follows); false = can't
function studioShot(cv, spec, w, sharp = 0) {
  const c = studioCam(spec.kind), px = Math.round(w * (sharp || Math.max(2, Math.min(3, (devicePixelRatio || 1) * 1.5)))), h = Math.round(px * c.ar);
  const move = spec.lid != null || spec.spin != null, key = JSON.stringify([spec.kind, spec.rolls, px, studioDark()]);
  if (cv.width !== px || cv.height !== h) { cv.width = px; cv.height = h; }
  const x = cv.getContext("2d"); x.clearRect(0, 0, px, h);
  if (!move && studioKept.has(key)) { x.drawImage(studioKept.get(key), 0, 0); return true; }
  const s = studioOpen(); if (!s) return false;
  const { gl, u } = s, b = studioBasis(c);
  if (s.cv.width !== px || s.cv.height !== h) { s.cv.width = px; s.cv.height = h; }
  gl.viewport(0, 0, px, h); gl.uniform2f(u("res"), px, h); gl.uniform1i(u("kind"), STUDIO_KIND[spec.kind]);
  gl.uniform3fv(u("ro"), b.ro); gl.uniform3fv(u("cr"), b.r); gl.uniform3fv(u("cu"), b.u); gl.uniform3fv(u("cf"), b.f);
  gl.uniform1f(u("foc"), c.f); gl.uniform1f(u("lid"), spec.lid ?? 1); gl.uniform1f(u("dark"), studioDark() ? 1 : 0); gl.uniform1f(u("spin"), spec.spin ?? .26);
  const A = [], B = [], D = [];
  for (let i = 0; i < 4; i++) {
    const r = spec.rolls[i], cs = r ? colsOf(r) : [];
    A.push(...studioLin(cs[0] || r?.hex), r ? Math.max(0, Math.min(1, (r.pct ?? 100) / 100)) : -1); B.push(...studioLin(cs[cs.length - 1] || r?.hex), cs.length ? 1 : 0); D.push(spec.drop?.[i] || 0);
  }
  gl.uniform4fv(u("colA"), A); gl.uniform4fv(u("colB"), B); gl.uniform1fv(u("drop"), D);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  x.drawImage(s.cv, 0, 0);
  if (!move) { const k = document.createElement("canvas"); k.width = px; k.height = h; k.getContext("2d").drawImage(cv, 0, 0); if (studioKept.size > 24) studioKept.delete(studioKept.keys().next().value); studioKept.set(key, k); }
  return true;
}
