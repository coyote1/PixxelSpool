// The moving picture of "When the bed is cool" (news.js): a warm bed cools down, then the print comes off by itself. A small 3D scene with a soft shadow and a floor that mirrors.
// newsCool(box) shows it and gives { dispose() }, or null when the browser has no WebGL. z goes up, the camera looks from -y.
function newsCool(box) {
  // matrices and shapes: { p: points, n: normals, i: corners of the triangles }
  const mul = (a, b) => { const o = new Array(16); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3]; return o; };
  const at = (x = 0, y = 0, z = 0) => [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1];
  const rz = (a) => { const c = Math.cos(a), s = Math.sin(a); return [c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]; };
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const unit = (a) => { const l = Math.hypot(...a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const view = (e, c) => { const z = unit(sub(e, c)), x = unit(cross([0, 0, 1], z)), y = cross(z, x); return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, e), -dot(y, e), -dot(z, e), 1]; };
  const grid = (nu, nv, f) => { const p = [], n = [], i = []; for (let u = 0; u <= nu; u++) for (let v = 0; v <= nv; v++) { const [a, b] = f(u / nu, v / nv, u, v); p.push(...a); n.push(...b); }
    for (let u = 0; u < nu; u++) for (let v = 0; v < nv; v++) { const a = u * (nv + 1) + v, b = a + nv + 1; i.push(a, b, a + 1, b, b + 1, a + 1); } return { p, n, i }; };
  const join = (...m) => { const o = { p: [], n: [], i: [] }; for (const x of m) { const k = o.p.length / 3; o.p.push(...x.p); o.n.push(...x.n); o.i.push(...x.i.map((j) => j + k)); } return o; };
  // a box with round edges, its middle at 0
  const slab = (w, d, h, r) => {
    const s = []; for (const e of [-1, 1]) for (let k = 0; k <= 4; k++) s.push([e, Math.tan((e < 0 ? k / 4 - 1 : k / 4) * Math.PI / 4)]);
    const H = [w / 2 - r, d / 2 - r, h / 2 - r], f = (ax, bx, cx, g) => grid(9, 9, (_, __, u, v) => { const n = [0, 0, 0]; n[ax] = s[u][1]; n[bx] = s[v][1]; n[cx] = g; const m = unit(n), c = [0, 0, 0]; c[ax] = s[u][0] * H[ax]; c[bx] = s[v][0] * H[bx]; c[cx] = g * H[cx]; return [[c[0] + m[0] * r, c[1] + m[1] * r, c[2] + m[2] * r], m]; });
    const o = join(f(0, 1, 2, 1), f(1, 2, 0, 1), f(2, 0, 1, 1), f(1, 0, 2, -1), f(2, 1, 0, -1), f(0, 2, 1, -1)); return o;
  };
  const LIGHT = `const vec3 KEY = vec3(.44, -.56, .70), RIM = vec3(-.72, .62, .31);
  vec3 tone(vec3 c) { c = max(mix(vec3(dot(c, vec3(.3, .59, .11))), c, 1.16), 0.) * .82; return pow(clamp(c * (2.51 * c + .03) / (c * (2.43 * c + .59) + .14), 0., 1.), vec3(1. / 2.2)); }`;
  const cv = document.createElement("canvas"), gl = cv.getContext("webgl2", { antialias: true, alpha: true, premultipliedAlpha: true });
  if (!gl) return null;
  const shader = (t, s) => { const x = gl.createShader(t); gl.shaderSource(x, s); gl.compileShader(x); return x; };
  const program = (v, f) => { const p = gl.createProgram(); gl.attachShader(p, shader(gl.VERTEX_SHADER, `#version 300 es\n${v}`)); gl.attachShader(p, shader(gl.FRAGMENT_SHADER, `#version 300 es\nprecision highp float; precision highp sampler2DShadow;\n${f}`)); gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error([...gl.getAttachedShaders(p).map((x) => gl.getShaderInfoLog(x)), gl.getProgramInfoLog(p)].join(" ")); const u = {}; for (let k = 0; k < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); k++) { const n = gl.getActiveUniform(p, k).name; u[n] = gl.getUniformLocation(p, n); } return { p, u }; };
  const VS = `layout(location=0) in vec3 a; layout(location=1) in vec3 n; uniform mat4 M, VP, SM; uniform float mir; out vec3 W, N, L, A; out vec4 S;
    void main() { vec4 w = M * vec4(a, 1.); W = w.xyz; N = transpose(inverse(mat3(M))) * n; L = a; A = normalize(mat3(M) * vec3(0., 0., 1.)); S = SM * vec4(W + normalize(N) * .012, 1.); if (mir > 0.) w.z = -w.z; gl_Position = VP * w; }`;
  // layer: how high the layers of a print are (0 = not printed, smooth)
  const MAIN = program(VS, `in vec3 W, N, L, A; in vec4 S; out vec4 o; ${LIGHT}
    uniform vec3 eye, col, col2, emi, lampc; uniform vec4 lamp, sun; uniform float mir, high, layer; uniform sampler2DShadow sm;
    float shade() { vec3 s = S.xyz * .5 + .5; if (any(greaterThan(abs(s - .5), vec3(.499)))) return 1.; float v = 0.; for (int x = -1; x < 2; x++) for (int y = -1; y < 2; y++) v += texture(sm, vec3(s.xy + vec2(x, y) * .0016, s.z - .0012)); return v / 9.; }
    float soft(vec3 r, vec3 c, float s, float g) { return smoothstep(s - .06 - g * .7, s + .04 + g * .25, dot(r, normalize(c))); }
    vec3 around(vec3 r, float g) {      // what shines in a surface: a studio with three soft lights
      vec3 c = mix(vec3(.018, .022, .032), vec3(.10, .13, .19), smoothstep(-.25, .9, r.z)); float k = 1. - g * .72;
      c += vec3(1., .97, .92) * soft(r, KEY, .90, g) * 3.4 * k; c += vec3(.42, .60, 1.) * soft(r, RIM, .87, g) * 2.0 * k;
      return (c + vec3(.8, .88, 1.) * soft(r, vec3(-.75, -.6, .28), .93, g) * .9 * k) * sun.xyz; }
    void main() {
      if (mir > 0. && W.z < 0.) discard;
      vec3 n = normalize(N), V = normalize(eye - W); bool back = !gl_FrontFacing; if (mir > 0.) back = !back;
      vec3 b = col; float ao = 1., rough = .42;
      if (layer > 0.) {      // the print: its colour runs upwards, every layer is round, inside it is open and dark
        b = mix(col, col2, clamp(L.z / high, 0., 1.)); if (back) n = -n;
        float f = L.z / layer, w = clamp(1. - fwidth(f) * 1.2, 0., 1.), s = (fract(f) * 2. - 1.) * w; n = normalize(n + A * s * .62); ao = 1. - .38 * s * s; if (back) ao *= mix(.35, 1., clamp(L.z / high, 0., 1.)); }
      b = pow(b, vec3(2.2));
      vec3 K = normalize(KEY), R = normalize(RIM), r = reflect(-V, n); float sh = shade(), nv = max(dot(n, V), 0.), low = mix(.55, 1., smoothstep(-.1, 1.1, W.z + n.z * .5));
      vec3 F0 = vec3(.045), F = F0 + (max(vec3(1. - rough), F0) - F0) * pow(1. - nv, 5.);
      vec3 dif = vec3(.20, .235, .30) * (.55 + .45 * n.z) * low + vec3(1., .96, .90) * 1.95 * max(dot(n, K), 0.) * sh + vec3(.36, .52, .95) * .75 * max(dot(n, R), 0.); dif *= sun.xyz;
      vec3 G = lamp.xyz - W; float d2 = dot(G, G); vec3 warm = lampc * lamp.w / (.25 + d2) * (max(dot(n, normalize(G)), 0.) * .8 + .2); dif += warm;
      vec3 c = b * dif * ao + F * around(r, rough) * mix(.35, 1., sh) * ao + F * warm * .6 + emi;
      float al = mir > 0. ? mir * exp(-W.z * 1.5) : 1.;
      o = vec4(tone(c) * al, al); }`);
  const DEEP = program(VS, `void main() { }`);
  const FLOOR = program(`uniform mat4 VP, SM; out vec3 W; out vec4 S; void main() { vec2 q = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1.; W = vec3(q * 26., 0.); S = SM * vec4(W, 1.); gl_Position = VP * vec4(W, 1.); }`,
    `in vec3 W; in vec4 S; out vec4 o; uniform vec3 mid, lampc; uniform vec4 lamp, sun; uniform sampler2DShadow sm; ${LIGHT}
    void main() { float d = length((W.xy - mid.xy) * vec2(.62, 1.)), near = exp(-d * d * .055); vec2 g = abs(fract(W.xy * 1.4 + .5) - .5) / fwidth(W.xy * 1.4); float line = (1. - min(min(g.x, g.y), 1.)) * exp(-d * d * .03) * .55;
      float sh = 0.; vec3 s = S.xyz * .5 + .5; if (all(lessThan(abs(s - .5), vec3(.499)))) for (int x = -2; x < 3; x++) for (int y = -2; y < 3; y++) sh += 1. - texture(sm, vec3(s.xy + vec2(x, y) * .0028, s.z - .001)); sh /= 25.;
      vec3 G = lamp.xyz - W; vec3 c = (vec3(.014, .017, .024) + vec3(.045, .055, .078) * line) * (1. - sh * .9) * (.4 + .6 * sun.x) + lampc * lamp.w / (.35 + dot(G, G)) * .035 * (1. - sh * .5);
      float al = max(near * .80, sh * .72 * exp(-d * d * .03)); o = vec4(tone(c) * max(al, line * near), al); }`);
  const DOT = program(`uniform mat4 V, P; uniform vec4 at; uniform vec2 form; out vec2 q; void main() { q = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2. - 1.; vec4 e = V * vec4(at.xyz, 1.); e.xy += q * at.w * vec2(1., form.y); gl_Position = P * e; }`,
    `in vec2 q; out vec4 o; uniform vec3 col; uniform vec2 form; void main() { float d = length(q), a = form.x < .5 ? pow(max(1. - d, 0.), 2.4) : smoothstep(.09, 0., abs(d - .88)); vec3 c = min(col * a, 1.); o = vec4(c, max(c.r, max(c.g, c.b)) * .8); }`);
  const mesh = (m) => { const vao = gl.createVertexArray(); gl.bindVertexArray(vao); [m.p, m.n].forEach((a, k) => { gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(a), gl.STATIC_DRAW); gl.enableVertexAttribArray(k); gl.vertexAttribPointer(k, 3, gl.FLOAT, false, 0, 0); });
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(m.i), gl.STATIC_DRAW); gl.bindVertexArray(null); return { vao, n: m.i.length }; };
  const SMAP = 1536, sm = gl.createTexture(), fb = gl.createFramebuffer(); gl.bindTexture(gl.TEXTURE_2D, sm); gl.texStorage2D(gl.TEXTURE_2D, 1, gl.DEPTH_COMPONENT24, SMAP, SMAP);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE], [gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, sm, 0); gl.drawBuffers([gl.NONE]); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  const empty = gl.createVertexArray(), calm = calmOn() || matchMedia("(prefers-reduced-motion: reduce)").matches, LEN = 10, STILL = 8.6, TAU = Math.PI * 2;
  const io = (k) => k * k * k * (k * (6 * k - 15) + 10), over = (k) => 1 + 2.4 * (k - 1) ** 3 + 1.4 * (k - 1) ** 2, mix = (a, b, k) => a + (b - a) * k, P = (t, a, b, e = io) => e(Math.min(1, Math.max(0, (t - a) / (b - a))));
  const rgb = (c) => [1, 3, 5].map((k) => parseInt(c.slice(k, k + 2), 16) / 255);
  // the things: the bed, the plate on it, a twisted vase
  const vase = mesh(grid(132, 46, (u, v) => { const f = (a, z) => { const r = (.30 + .235 * Math.sin(Math.PI * (.14 + z * .76))) * (1 + .085 * Math.cos(6 * (a + z * .9))); return [r * Math.cos(a), r * Math.sin(a), z * 1.5]; }, a = f(u * TAU, v), e = .002; return [a, unit(cross(sub(f(u * TAU + e, v), a), sub(f(u * TAU, v + e), a)))]; }));
  const bed = mesh(slab(3.6, 2.8, .12, .05)), plate = mesh(slab(3.3, 2.5, .09, .035)), hud = document.createElement("div");
  hud.className = "nfhud"; hud.innerHTML = `<span class="nfpill"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 20c-2.500-3 2.500-5 0-8s2.500-5 0-8M12 20c-2.500-3 2.500-5 0-8s2.500-5 0-8M17 20c-2.500-3 2.500-5 0-8s2.500-5 0-8"/></svg><b></b></span><span class="nfpush"><img src="static/icon-180.png" alt=""><span><small>PixxelSpool</small><b>${esc(L("Take off the print: {0}").split(":")[0].trim())}</b></span></span>`; box.append(cv, hud);
  const [pill, push] = hud.children, deg = pill.querySelector("b");
  let solid, dots, lamp, sun, VPm, w = 1, h = 1, dpr = Math.min(2, devicePixelRatio || 1), slow = 0, last = 0; const lampc = rgb("#ff5a18");
  function draw(t) {
    const T = mix(1, 0, P(t, .8, 6, (k) => 1 - (1 - k) ** 1.9)), up = P(t, 6.4, 7.3, over), glow = T ** 1.6, dot = (x, y, z, s, c, a, ring = 0, tall = 1) => { if (a > .003) dots.push([x, y, z, s, rgb(c).map((v) => v * a), ring, tall]); };
    const m = rz(up * .5 + Math.max(0, t - 6.4) * .3); m[14] = .215 + up * .42 + Math.sin(t * 2.2) * .03 * up;
    solid.push([bed, at(0, 0, .06), { c: "#23252d" }], [plate, at(0, 0, .17), { c: "#6b5a3a", e: [.95 * glow, .07 * glow, .005 * glow] }], [vase, m, { c: "#2f55e8", c2: "#4fb4ff", layer: .026 }]);
    lamp = [0, -.5, .55, .95 * glow + .001]; sun = [mix(1.08, .92, T), mix(1.08, .84, T), mix(1.12, .80, T), 1];
    for (let i = 0; i < 24; i++) { const q = (t * .3 + i * .377) % 1; dot(-1.5 + (i * .618 % 1) * 3 + Math.sin(q * 5 + i) * .1, -1 + (i * .377 % 1) * 1.9, .25 + q * 1.8, .22 + q * .32, "#ff7a3a", .20 * Math.sin(q * Math.PI) * glow, 0, 1.5); }
    if (up > 0) { const q = P(t, 6.5, 7.8, (k) => 1 - (1 - k) ** 3); dot(0, 0, .3, .5 + q * 1.5, "#7fb8ff", .5 * (1 - q), 1, .28); }
    const c = `${Math.round(mix(28, 60, T))} °C`; if (deg.textContent !== c) deg.textContent = c; pill.style.setProperty("--c", T > .5 ? "#ff8a4c" : T > .12 ? "#ffc25c" : "#7cc4ff");
    const q = [0, 1, 3].map((r) => VPm[r] * -1.5 + VPm[8 + r] * 1.9 + VPm[12 + r]), hw = pill.offsetWidth / 2 + 8; pill.style.transform = `translate(${Math.max(hw, (q[0] / q[2] * .5 + .5) * w).toFixed(1)}px, ${((.5 - q[1] / q[2] * .5) * h).toFixed(1)}px) translate(-50%, -50%)`; pill.style.opacity = 1;
    push.style.opacity = P(t, 7, 7.3); push.style.transform = `translateY(${((1 - P(t, 7, 7.7, over)) * -60).toFixed(1)}px)`;
  }
  const run = (P, list) => { for (const [m, M, o] of list) { const u = P.u; gl.uniformMatrix4fv(u.M, false, M); if (u.col) { gl.uniform3fv(u.col, rgb(o.c)); gl.uniform3fv(u.col2, rgb(o.c2 || o.c)); gl.uniform3fv(u.emi, o.e || [0, 0, 0]); gl.uniform1f(u.layer, o.layer || 0); gl.uniform1f(u.high, 1.5); } gl.bindVertexArray(m.vao); gl.drawElements(gl.TRIANGLES, m.n, gl.UNSIGNED_INT, 0); } };
  function frame(t) {
    const W = Math.round(w * dpr), H = Math.round(h * dpr); if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; }
    const az = mix(.26, -.12, t / LEN), el = .27, c = [0, 0, 1.08], f = 5.4, D = Math.max(1.325, 2.3 * h / w) * f + 1.2;
    const eye = [c[0] + Math.sin(az) * Math.cos(el) * D, c[1] - Math.cos(az) * Math.cos(el) * D, c[2] + Math.sin(el) * D], Vm = view(eye, c), n = Math.max(.5, D - 14), far = D + 40, Pm = [f * h / w, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + n) / (n - far), -1, 0, 0, 2 * far * n / (n - far), 0]; VPm = mul(Pm, Vm);
    const R = 3.55, k = unit([.44, -.56, .70]), Sv = view([c[0] + k[0] * 12, c[1] + k[1] * 12, .8 + k[2] * 12], [c[0], c[1], .8]), SM = mul([1 / R, 0, 0, 0, 0, 1 / R, 0, 0, 0, 0, -1 / 12, 0, 0, 0, -1, 1], Sv);
    solid = []; dots = []; draw(t);
    gl.enable(gl.DEPTH_TEST); gl.depthMask(true); gl.disable(gl.BLEND); gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.viewport(0, 0, SMAP, SMAP); gl.clear(gl.DEPTH_BUFFER_BIT); gl.useProgram(DEEP.p); gl.uniformMatrix4fv(DEEP.u.VP, false, SM); gl.uniform1f(DEEP.u.mir, 0); run(DEEP, solid);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.viewport(0, 0, W, H); gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, sm);
    const main = (e, mir) => { const u = MAIN.u; gl.useProgram(MAIN.p); gl.uniformMatrix4fv(u.VP, false, VPm); gl.uniformMatrix4fv(u.SM, false, SM); gl.uniform3fv(u.eye, e); gl.uniform1f(u.mir, mir); gl.uniform4fv(u.lamp, lamp); gl.uniform3fv(u.lampc, lampc); gl.uniform4fv(u.sun, sun); gl.uniform1i(u.sm, 0); };
    // what the floor mirrors, then the floor half over it
    main([eye[0], eye[1], -eye[2]], .55); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); run(MAIN, solid); gl.clear(gl.DEPTH_BUFFER_BIT);
    { const u = FLOOR.u; gl.useProgram(FLOOR.p); gl.bindVertexArray(empty); gl.uniformMatrix4fv(u.VP, false, VPm); gl.uniformMatrix4fv(u.SM, false, SM); gl.uniform3fv(u.mid, [c[0], c[1], 0]); gl.uniform4fv(u.lamp, lamp); gl.uniform3fv(u.lampc, lampc); gl.uniform4fv(u.sun, sun); gl.uniform1i(u.sm, 0); gl.depthMask(false); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); gl.depthMask(true); }
    main(eye, 0); gl.disable(gl.BLEND); run(MAIN, solid); gl.enable(gl.BLEND); gl.depthMask(false);
    { const u = DOT.u; gl.useProgram(DOT.p); gl.bindVertexArray(empty); gl.uniformMatrix4fv(u.V, false, Vm); gl.uniformMatrix4fv(u.P, false, Pm); for (const [x, y, z, s, col, ring, tall] of dots) { gl.uniform4f(u.at, x, y, z, s); gl.uniform3fv(u.col, col); gl.uniform2f(u.form, ring, tall); gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4); } }
    gl.depthMask(true);
  }
  const fit = () => { w = box.clientWidth || 1; h = box.clientHeight || 1; };
  // it stands still while nobody sees it. A lost graphics card that comes back gets a new scene
  let raf = 0, seen = true, dead = false, again = null;
  const wake = () => { if (!raf && !dead && seen && box.clientWidth && !gl.isContextLost()) { last = 0; raf = requestAnimationFrame(tick); } };
  const size = new ResizeObserver(() => { fit(); wake(); }), sight = new IntersectionObserver((es) => { seen = es.at(-1).isIntersecting; wake(); }, { rootMargin: "80px" });
  const end = () => { if (dead) return again?.dispose(); dead = true; cancelAnimationFrame(raf); size.disconnect(); sight.disconnect(); gl.getExtension("WEBGL_lose_context")?.loseContext(); };
  cv.addEventListener("webglcontextlost", (e) => { if (!dead) e.preventDefault(); });
  cv.addEventListener("webglcontextrestored", () => { if (dead) return; end(); cv.remove(); hud.remove(); try { again = newsCool(box); } catch (e) { /* the tile stays without its picture */ } });
  let t0 = 0; const tick = (now) => {
    raf = 0; if (!cv.isConnected) return end(); if (!seen || !box.clientWidth || gl.isContextLost()) return;
    if (calm) return frame(STILL);
    if (!t0) t0 = now; const t = (now - t0) / 1000 % LEN, dim = Math.min(1, t / .45, (LEN - t) / .45); frame(t); cv.style.opacity = hud.style.opacity = dim.toFixed(2);
    // a slow device gets a coarser picture instead of a stuttering one
    if (last && now - last > 40) slow++; else if (slow) slow -= .25; last = now; if (slow > 12 && dpr > .8) { dpr *= .75; slow = 0; }
    raf = requestAnimationFrame(tick); };
  size.observe(box); sight.observe(box); fit(); wake(); return { dispose: end };
}
