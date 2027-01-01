// Smoke and fire for tablets and phones: the same clouds as SMOKE_FS and FIRE_FS in shaders.js, but worked out once per shape instead of once per pixel.
// The shape is stored as a stack of level slices laid out side by side in one flat picture (a sheet). Each texel holds its own slice and the one above,
// so one read gives a point anywhere between them, where a 3D texture costs these chips two. The light is stored the same way, coarser.
// Everything is kept in plain 8 bit channels (two of them for a distance), so it works without any float extension.
import { BoxGeometry, Color, DepthTexture, Matrix4, Mesh, NoBlending, NearestFilter, LinearFilter, OrthographicCamera, PlaneGeometry, RGFormat, RedFormat, Scene, ShaderMaterial, UnsignedIntType, Vector3, Vector4, WebGLRenderTarget } from 'three';
import { COMMON, FULL_VS, INDIRECT } from './shaders.js';

const U = value => ({ value });
const quad = new Mesh(new PlaneGeometry(2, 2)), qs = new Scene(), qcam = new OrthographicCamera(-1, 1, 1, -1, 0, 1); quad.frustumCulled = false; qs.add(quad);
// Fills a target, or one mip level of it, with a material.
export function paint(R, mat, target, level = 0) { quad.material = mat; R.setRenderTarget(target, 0, level); R.render(qs, qcam); }
// Materials that fill sheets stay for as long as the studio does: the next throw then starts without waiting for a shader.
const kits = new WeakMap();
export function brush(env, key, fs, uniforms, defines = {}) {
  const kit = kits.get(env.renderer) || kits.set(env.renderer, {}).get(env.renderer); let m = kit[key];
  if (!m) { const u = {}; for (const k in uniforms) u[k] = U(uniforms[k].value); m = kit[key] = new ShaderMaterial({ vertexShader: FULL_VS, fragmentShader: fs, defines, uniforms: u, depthTest: false, depthWrite: false, blending: NoBlending }); }
  for (const k in uniforms) m.uniforms[k].value = uniforms[k].value; return m;
}
// The last drawn material of each kind is let go only when the next one is, so its shader is never compiled twice.
export function retire(env, key, mat) { const kit = kits.get(env.renderer) || kits.set(env.renderer, {}).get(env.renderer); kit['~' + key]?.dispose(); kit['~' + key] = mat; }

// uGrid: texels along a slice, slices, slices in a row, 1 / size of the sheet
const SHEET = /* glsl */`
uniform vec3 uBoxA, uBoxS; uniform vec4 uGrid;
vec3 spot(){ vec2 t = floor(gl_FragCoord.xy / uGrid.x), u = gl_FragCoord.xy - t * uGrid.x; return uBoxA + uBoxS * vec3(u.x / uGrid.x, (t.x + t.y * uGrid.z + .5) / uGrid.y, u.y / uGrid.x); }
vec2 split(float v){ v = clamp(v, 0., 1.) * 255.; return vec2(floor(v) / 255., fract(v)); }`;
// A stored shape at a point of its box (0..1).
const LOOK = /* glsl */`
uniform sampler2D tVol; uniform vec4 uGrid; uniform vec3 uBoxA, uBoxS;
vec4 pairAt(vec3 q, out float k){ float y = clamp(q.y * uGrid.y - .5, 0., uGrid.y - 1.), i = min(floor(y), uGrid.y - 2.), r = floor(i / uGrid.z);
  k = y - i; return textureLod(tVol, (clamp(q.xz * uGrid.x, .5, uGrid.x - .5) + uGrid.x * vec2(i - r * uGrid.z, r)) * uGrid.w, 0.); }`;
const PAIR_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform sampler2D tSrc; uniform vec4 uGrid;
void main(){ ivec2 p = ivec2(gl_FragCoord.xy); int n = int(uGrid.x), c = int(uGrid.z), i = min(p.x / n + p.y / n * c + 1, int(uGrid.y) - 1);
  gl_FragColor = vec4(texelFetch(tSrc, p, 0).rg, texelFetch(tSrc, p - p / n * n + ivec2(i % c, i / c) * n, 0).rg); }`;

const SMOKE_SHAPE_FS = /* glsl */`
precision highp float; uniform vec4 uPuff[PUFFS]; uniform vec3 uC;
${SHEET}
${COMMON.slice(COMMON.indexOf('float hash13'), COMMON.indexOf('vec3 ambient'))}
float base(vec3 p){ float d = 1e3; for (int i = 0; i < PUFFS; i++) { vec4 b = uPuff[i]; if (b.w < .01) continue; float e = length(p - b.xyz) - b.w; float h = max(.24 - abs(d - e), 0.) / .24; d = min(d, e) - h * h * .06; } return d; }
float rough(vec3 p){ vec3 q = p * 3.1 + uC * 7.; return (vnoise(q * .8) - .5) * .30 + (vnoise(q * 1.9 + 4.) - .5) * .11 + (vnoise(q * 4.3) - .5) * .022; }
void main(){ vec3 p = spot(); float d = base(p); if (d < .35 && d > -.5) d += rough(p); gl_FragColor = vec4(split((d + .8) / 1.5), 0., 1.); }`;
const DIST = /* glsl */`float dist(vec3 q){ float k; vec4 v = pairAt(q, k); return mix(v.x + v.y / 255., v.z + v.w / 255., k) * 1.5 - .8; }`;

const WALLS = 5.4; // width of the map of what stands between the cloud and the sun
// What reaches the cloud: rgb all soft light on it, a how much of the sun is left behind the cloud itself and the walls around it. Same sums as SMOKE_FS.
const SMOKE_LIGHT_FS = /* glsl */`
${COMMON}
uniform vec3 uC, uRoom; uniform float uFloor; uniform sampler2D tSky; uniform vec4 uSkyAt, uGrid2; uniform sampler2D tWalls; uniform mat4 uWallsM;
${INDIRECT}
${LOOK}
${DIST}
float map(vec3 p){ vec3 q = (p - uBoxA) / uBoxS, k = clamp(q, 0., 1.); return dist(k) + length((q - k) * uBoxS); }
void main(){
  vec2 t = floor(gl_FragCoord.xy / uGrid2.x), u = gl_FragCoord.xy - t * uGrid2.x; vec3 p = uBoxA + uBoxS * vec3(u.x / uGrid2.x, (t.x + t.y * uGrid2.z + .5) / uGrid2.y, u.y / uGrid2.x);
  float d = map(p); if (d < -.14 || d > .22) { gl_FragColor = vec4(0.); return; } // never seen
  vec2 e = vec2(.05, -.05); vec3 n = normalize(e.xyy * map(p + e.xyy) + e.yyx * map(p + e.yyx) + e.yxy * map(p + e.yxy) + e.xxx * map(p + e.xxx) + 1e-6);
  p -= n * min(d, 0.); // texels just inside carry the light of the surface over them
  float ao = 0.; for (int i = 1; i <= 4; i++) { float s = float(i) * .11; ao += (s - map(p + n * s)) * exp2(-float(i)) * 2.4; } ao = clamp(1. - ao * 1.15, .25, 1.);
  float th = 0.; for (int i = 1; i <= 4; i++) { float s = float(i) * .13; th += max(0., s - map(p + uSun * s)); }
  vec3 o = p - uC; float b = dot(o, uSun), sun = 0.; vec3 s = (uWallsM * vec4(p + uSun * max(-b + sqrt(max(b * b - dot(o, o) + 4.2, 0.)), 0.), 1.)).xyz * .5 + .5; // where the ray to the sun leaves the cloud, so that it does not shade itself twice
  for (int i = 0; i < 16; i++) sun += step(s.z, textureLod(tWalls, s.xy + vogel(float(i), 16., 0.) * .4 / WALLS, 0.).r) / 16.;
  float low = smoothstep(-.1, .9, p.y - uFloor), sky = texture2D(tSky, (p.xz - uSkyAt.xy) / uSkyAt.z).r, open = sky < .9 ? smoothstep(.02, .42, sky * 1.275) : 1.;
  vec3 soak = mix(uRoom * (1.15 + .45 * n.y), ambient(n) + uSkyCol * .18, open);
#ifdef BOUNCE
  if (sky < .9) soak = indirect(p, n) * (1.2 + .3 * n.y);
#endif
  gl_FragColor = vec4(sqrt(soak * mix(.62, 1.12, low) * mix(ao, 1., .3) / 3.), exp(-th * 1.7) * sun);
}`;
const SMOKE_DRAW_FS = /* glsl */`
precision highp float; precision highp sampler2D; varying vec3 vW;
uniform vec3 uSun, uSunCol, uAir, uAirSun; uniform float uHaze, uA; uniform mat4 uVP; uniform sampler2D tLit; uniform vec4 uGrid2;
${LOOK}
${DIST}
vec4 lit(vec3 q){ float y = clamp(q.y * uGrid2.y - .5, 0., uGrid2.y - 1.), i = min(floor(y), uGrid2.y - 2.), r = floor(i / uGrid2.z), s = floor((i + 1.) / uGrid2.z); vec2 u = clamp(q.xz * uGrid2.x, .5, uGrid2.x - .5);
  return mix(texture2D(tLit, (u + uGrid2.x * vec2(i - r * uGrid2.z, r)) * uGrid2.w), texture2D(tLit, (u + uGrid2.x * vec2(i + 1. - s * uGrid2.z, s)) * uGrid2.w), y - i); }
void main(){
  vec3 ro = cameraPosition, rd = normalize(vW - ro), k = 1. / (rd + 1e-6), a3 = (uBoxA - ro) * k, b3 = a3 + uBoxS * k, lo = min(a3, b3), hi = max(a3, b3);
  float t = max(max(lo.x, lo.y), max(lo.z, .02)), T = min(min(hi.x, hi.y), hi.z), best = 1e3, bt = t, d; if (T <= t) discard;
  vec3 q0 = (ro - uBoxA) / uBoxS, dq = rd / uBoxS;
  for (int i = 0; i < STEPS; i++) { d = dist(q0 + dq * t); if (d < best) { best = d; bt = t; } if (d < .006) break; t += max(d * .72, .012); if (t > T) break; }
  float a = best < .006 ? 1. : 1. - smoothstep(0., .10, best); a *= a * uA; if (a < .01) discard;
  vec3 p = ro + rd * bt, q = q0 + dq * bt, e = .05 / uBoxS; vec2 s = vec2(1., -1.);
  vec3 n = normalize(s.xyy * dist(q + e * s.xyy) + s.yyx * dist(q + e * s.yyx) + s.yxy * dist(q + e * s.yxy) + s.xxx * dist(q + e));
  vec4 v = lit(q); float nl = dot(n, uSun), edge = 1. - max(dot(n, -rd), 0.);
  // thin edges let the sun through, strongest when you look toward it
  vec3 L = v.rgb * v.rgb * 3. + uSunCol * v.a * (smoothstep(-.6, 1., nl) * .95 + edge * edge * edge * smoothstep(-.35, .7, nl) * (.3 + .7 * max(dot(rd, uSun), 0.)));
  vec3 c = vec3(.97, .975, .985) * L; if (uHaze > .001) { float w = max(dot(rd, uSun), 0.); c = mix(c, mix(uAir, uAirSun, w * w), (1. - exp(-max(bt - 2., 0.) * .017)) * uHaze); }
  vec4 cp = uVP * vec4(p, 1.); gl_FragDepth = clamp(cp.z / cp.w * .5 + .5, 0., 1.);
  gl_FragColor = vec4(c, 1.) * a;
}`;

// Fire: how deep a point is inside the flames, 0 at their skin and 1 at the floor.
const FIRE_SHAPE_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform vec3 uC; uniform float uK, uSize, uRad; uniform sampler2D tHigh;
${SHEET}
${COMMON.slice(COMMON.indexOf('float hash13'), COMMON.indexOf('vec3 ambient'))}
float flame(vec3 p){
  vec2 q = p.xz - uC.xz; float r = length(q) / uRad; if (r > 1.15) return -1.;
  float f = texelFetch(tHigh, ivec2((vec2(p.x, -p.z) / uSize + .5) * 2048.), 0).r; if (abs(f - uC.y) > .55) return -1.;
  float edge = r + (vnoise(vec3(q * 2.6, 3.)) - .5) * .5, body = 1. - smoothstep(uK * .55, uK * .98, edge); if (body <= 0.) return -1.;
  vec2 w = q + vec2(vnoise(vec3(q * 3., p.y * 2.)) - .5, vnoise(vec3(q * 3. + 9., p.y * 2.)) - .5) * (p.y - f) * .7;
  float t = vnoise(vec3(w * 7.5, 1.)) * .6 + vnoise(vec3(w * 15., 4.)) * .4; t = smoothstep(.28, .8, t);
  return 1. - (p.y - f) / (.03 + body * (.05 + .80 * t * t) * (1.1 - .55 * r));
}
void main(){ gl_FragColor = vec4(clamp(flame(spot()) + .15, 0., 1.), 0., 0., 1.); }`;
// How high the fire reaches in every block of 4 by 4 columns, 0..1 of the box.
const FIRE_TOPS_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform sampler2D tSrc; uniform vec4 uGrid;
void main(){ ivec2 b = ivec2(gl_FragCoord.xy) * 4; int n = int(uGrid.x), c = int(uGrid.z), top = 0;
  for (int i = int(uGrid.y) - 1; i >= 0 && top == 0; i--) for (int k = 0; k < 16; k++) if (texelFetch(tSrc, ivec2(i % c, i / c) * n + b + ivec2(k % 4, k / 4), 0).r > .15) top = i + 1;
  gl_FragColor = vec4(float(top) / uGrid.y, 0., 0., 1.); }`;
// How far it is from a point to the nearest fire, up to three blocks: that much can be skipped at once. Half as fine as the fire itself.
const FIRE_FREE_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform sampler2D tTops; uniform vec3 uBoxS; uniform vec4 uGrid, uGrid2;
void main(){
  vec2 t = floor(gl_FragCoord.xy / uGrid2.x), u = (gl_FragCoord.xy - t * uGrid2.x) * .5; int n = int(uGrid.x) / 4; ivec2 c = ivec2(u); float y = (t.x + t.y * uGrid2.z + .5) / uGrid2.y, w = uBoxS.x / float(n), best = 1.;
  for (int j = -3; j <= 3; j++) for (int i = -3; i <= 3; i++) { ivec2 b = c + ivec2(i, j); if (b.x < 0 || b.y < 0 || b.x >= n || b.y >= n) continue; float top = texelFetch(tTops, b, 0).r; if (top <= 0.) continue;
    vec2 o = max(max(vec2(b) - u, u - vec2(b) - 1.), 0.) * w; best = min(best, length(vec3(o, max(y - top, 0.) * uBoxS.y))); }
  gl_FragColor = vec4(min(best, w * 3.) / .3, 0., 0., 1.); }`;
// r, g: depth in the fire in this slice and the next, b, a: the way to the nearest fire from there.
const FIRE_PAIR_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform sampler2D tSrc, tFree; uniform vec4 uGrid, uGrid2;
void main(){ ivec2 p = ivec2(gl_FragCoord.xy); int n = int(uGrid.x), c = int(uGrid.z), i = p.x / n + p.y / n * c, k = min(i + 1, int(uGrid.y) - 1); ivec2 q = p - p / n * n; vec2 u = clamp((vec2(q) + .5) * .5, .5, uGrid2.x - .5), f = vec2(i / 2, k / 2), r = floor(f / uGrid2.z);
  gl_FragColor = vec4(texelFetch(tSrc, p, 0).r, texelFetch(tSrc, q + ivec2(k % c, k / c) * n, 0).r, textureLod(tFree, (u + uGrid2.x * vec2(f.x - r.x * uGrid2.z, r.x)) * uGrid2.w, 0.).r, textureLod(tFree, (u + uGrid2.x * vec2(f.y - r.y * uGrid2.z, r.y)) * uGrid2.w, 0.).r); }`;
const FIRE_DRAW_FS = /* glsl */`
precision highp float; precision highp sampler2D; varying vec3 vW; uniform vec3 uC, uCol, uCol2; uniform float uA; uniform mat4 uVP;
${LOOK}
vec2 look(vec3 q){ float k; vec4 v = pairAt(q, k); return mix(v.xz, v.yw, k) * vec2(1., .3) - vec2(.15, .045); } // depth in the fire, and the way that is surely free
// How much fire lies between two looks: the sum of smoothstep(0., .4, d) over d, so that long steps show no layers.
float thick(float d){ float u = clamp(d * 2.5, 0., 1.); return .4 * u * u * u * (1. - u * .5) + max(d - .4, 0.); }
void main(){
  vec3 ro = cameraPosition, rd = normalize(vW - ro), k = 1. / (rd + 1e-6), a3 = (uBoxA - ro) * k, b3 = a3 + uBoxS * k, lo = min(a3, b3), hi = max(a3, b3);
  float t = max(max(lo.x, lo.y), max(lo.z, .02)), T = min(min(hi.x, hi.y), hi.z), A = 0., z = -1.; if (T <= t) discard;
  vec3 q0 = (ro - uBoxA) / uBoxS, dq = rd / uBoxS, C = vec3(0.); vec2 v = look(q0 + dq * t); float d0 = v.x, F0 = thick(d0);
  for (int i = 0; i < STEPS; i++) { float dt = max(v.y, .028); t += dt; v = look(q0 + dq * t); float d = v.x, F = thick(d), m = abs(d - d0) < .01 ? smoothstep(0., .4, d) : (F - F0) / (d - d0); d0 = d; F0 = F;
    if (m > .001) { float al = 1. - exp(-m * dt * 13.), y = (ro.y + rd.y * (t - dt * .5) - uC.y) * 2.; vec3 col = mix(uCol * vec3(.34, .26, .24), uCol, smoothstep(.02, .30, y)); col = mix(col, uCol2, smoothstep(.34, 1., y) * .85); C += (1. - A) * al * col; A += (1. - A) * al; if (z < 0. && A > .25) z = t - .015; if (A > .97) break; }
    if (t > T) break; }
  A *= uA; if (A < .01) discard; if (z < 0.) z = t;
  vec4 cp = uVP * vec4(ro + rd * z, 1.); gl_FragDepth = clamp(cp.z / cp.w * .5 + .5, 0., 1.);
  gl_FragColor = vec4(C * uA, A);
}`;

// A shape in a box of the world and everything needed to draw it. n: texels along a side, h: slices.
class Volume {
  constructor(env, min, max, n, h, row) {
    this.env = env; this.size = [n, h]; const w = n * row, t = { minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false, depthBuffer: false }; this.row = row;
    this.raw = new WebGLRenderTarget(w, n * Math.ceil(h / row), { ...t, format: RGFormat, minFilter: NearestFilter, magFilter: NearestFilter }); this.rt = new WebGLRenderTarget(w, w, t);
    this.u = { tVol: U(this.rt.texture), uGrid: U(new Vector4(n, h, row, 1 / w)), uBoxA: U(min), uBoxS: U(max.clone().sub(min)) }; this.targets = [this.raw, this.rt]; this.shape = true; // what has to be worked out again
    this.geo = new BoxGeometry(...this.u.uBoxS.value.toArray()); this.centre = min.clone().add(max).multiplyScalar(.5);
  }
  // fine 0..1: how much of the sheet to use. A shape that changes every frame is kept coarser.
  fill(key, fs, uniforms, defines, fine) {
    const [N, H] = this.size, n = Math.round(N * fine), h = Math.round(H * fine), g = this.u.uGrid.value.set(n, h, this.row, 1 / (N * this.row)), W = n * this.row, rows = n * Math.ceil(h / this.row), R = this.env.renderer;
    for (const t of [this.raw, this.rt]) { t.viewport.set(0, 0, W, rows); } const { uBoxA, uBoxS, uGrid } = this.u;
    paint(R, brush(this.env, key, fs, { ...uniforms, uBoxA, uBoxS, uGrid }, defines), this.raw); this.join(R, n, h);
  }
  join(R) { paint(R, brush(this.env, 'pair', PAIR_FS, { tSrc: U(this.raw.texture), uGrid: this.u.uGrid }), this.rt); }
  // after a lost context the textures are gone and everything is worked out again
  get gone() { return !this.env.renderer.properties.get(this.rt.texture).__webglTexture; }
  dispose() { for (const t of this.targets) t.dispose(); this.geo.dispose(); }
}

export class SmokeVolume extends Volume {
  // puffs: where they end up, [{p, r}], from: where they all start. at: the storey it lies on.
  constructor(env, puffs, from, c, floor, at, uP) {
    const a = from.clone(), b = from.clone(); for (const f of puffs) { a.min(f.p.clone().subScalar(f.r)); b.max(f.p.clone().addScalar(f.r)); }
    super(env, a.subScalar(.26), b.addScalar(.26), 96, 64, 8); this.at = at; this.uP = uP; this.pack = new Float32Array(uP.length * 4); this.light = true; this.uFloor = U(floor); this.uC = U(c);
    const n = 48, h = 36; this.lit = new WebGLRenderTarget(n * 6, n * 6, { minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false, depthBuffer: false }); this.targets.push(this.lit); this.u.tLit = U(this.lit.texture); this.u.uGrid2 = U(new Vector4(n, h, 6, 1 / (n * 6)));
    const near = { minFilter: NearestFilter, magFilter: NearestFilter }; this.sh = new WebGLRenderTarget(256, 256, { ...near, format: RedFormat, generateMipmaps: false }); this.sh.depthTexture = Object.assign(new DepthTexture(256, 256, UnsignedIntType), near);
    this.targets.push(this.sh, this.sh.depthTexture); this.cam = new OrthographicCamera(-WALLS / 2, WALLS / 2, WALLS / 2, -WALLS / 2, 0, 70); this.uWallsM = U(new Matrix4()); this.seen = '';
  }
  // The walls and roofs of the real map between the cloud and the sun, drawn again only when the sun has moved or a storey was lifted off or put back.
  // The large shadow map is no use here: on a tablet it belongs to whatever light was stored last, which may be that of the other side.
  walls() {
    const { env: { renderer: R, stored: { st } }, cam } = this, sun = this.env.u.light.uSun.value, parts = [], there = o => o.isMesh && o.visible && !(o.material.uniforms?.uLift?.value > .01);
    for (const o of st.casters.children) parts.push(o); for (const o of st.reals.children) parts.push(o); const key = sun.toArray().map(x => x.toFixed(4)).join() + parts.map(o => o === st.reals || there(o) ? 1 : 0).join(''); if (key === this.seen) return; this.seen = key; this.light = true;
    const old = R.getRenderTarget(), vis = parts.map(o => o.visible), c = R.getClearColor(new Color()), a = R.getClearAlpha(); for (const o of parts) o.visible = o === st.reals || there(o);
    cam.position.copy(this.uC.value).addScaledVector(sun, 60); cam.lookAt(this.uC.value); cam.updateMatrixWorld(true); this.uWallsM.value.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse);
    R.setRenderTarget(this.sh); R.setClearColor(0xffffff, 1); R.clear(); R.render(st.casters, cam); parts.forEach((o, i) => { o.visible = vis[i]; }); R.setClearColor(c, a); R.setRenderTarget(old);
  }
  material(vs, o, uniforms) { const l = this.env.u.light; return new ShaderMaterial({ vertexShader: vs, fragmentShader: this.env.finish ? this.env.finish(SMOKE_DRAW_FS) : SMOKE_DRAW_FS, defines: { STEPS: 30 }, ...o, uniforms: { uSun: l.uSun, uSunCol: l.uSunCol, uAir: l.uAir, uAirSun: l.uAirSun, uHaze: l.uHaze, uVP: this.env.u.vp, ...this.u, ...uniforms } }); }
  prepare(done) {
    if (this.gone) { this.shape = this.light = true; this.seen = ''; } this.walls(); if (!this.shape && !this.light) return; const { env, at, uC } = this, R = env.renderer, old = R.getRenderTarget();
    if (this.shape) { this.uP.forEach((v, i) => v.toArray(this.pack, i * 4)); this.fill('smoke', SMOKE_SHAPE_FS, { uPuff: U(this.pack), uC }, { PUFFS: this.uP.length }, done ? 1 : .625); }
    const { tVol, uGrid, uBoxA, uBoxS, uGrid2 } = this.u; paint(R, brush(env, at.bounce ? 'lightB' : 'light', SMOKE_LIGHT_FS, { ...env.u.light, ...at.bounce, tVol, uGrid, uBoxA, uBoxS, uGrid2, uC, uFloor: this.uFloor, uRoom: env.u.room, tSky: at.tSky, uSkyAt: at.skyAt, tWalls: U(this.sh.depthTexture), uWallsM: this.uWallsM }, { ...env.defines, WALLS: WALLS.toFixed(1), ...(at.bounce && { BOUNCE: 1 }) }), this.lit);
    this.shape = this.light = false; R.setRenderTarget(old);
  }
}
export class FireVolume extends Volume {
  constructor(env, c, rad, at) {
    super(env, new Vector3(-rad * 1.15, -.5, -rad * 1.15).add(c), new Vector3(rad * 1.15, .85, rad * 1.15).add(c), 128, 64, 8); this.at = at; this.own = { uC: U(c), uK: U(0), uRad: U(rad), uSize: at.size, tHigh: at.tHigh };
    const t = { generateMipmaps: false, depthBuffer: false, format: RedFormat }; this.tops = new WebGLRenderTarget(32, 32, { ...t, minFilter: NearestFilter, magFilter: NearestFilter }); this.free = new WebGLRenderTarget(512, 512, { ...t, minFilter: LinearFilter, magFilter: LinearFilter }); this.targets.push(this.tops, this.free); this.half = U(new Vector4());
  }
  join(R, n, h) {
    const { uGrid, uBoxS } = this.u, env = this.env, tSrc = U(this.raw.texture), uGrid2 = this.half; uGrid2.value.set(n / 2, h / 2, 8, 1 / 512); this.tops.viewport.set(0, 0, n / 4, n / 4); this.free.viewport.set(0, 0, n * 4, n / 2 * Math.ceil(h / 16));
    paint(R, brush(env, 'tops', FIRE_TOPS_FS, { tSrc, uGrid }), this.tops); paint(R, brush(env, 'free', FIRE_FREE_FS, { tTops: U(this.tops.texture), uBoxS, uGrid, uGrid2 }), this.free); paint(R, brush(env, 'pairs', FIRE_PAIR_FS, { tSrc, tFree: U(this.free.texture), uGrid, uGrid2 }), this.rt);
  }
  material(vs, o, uniforms) { return new ShaderMaterial({ vertexShader: vs, fragmentShader: this.env.finish ? this.env.finish(FIRE_DRAW_FS) : FIRE_DRAW_FS, defines: { STEPS: 70 }, ...o, uniforms: { uVP: this.env.u.vp, uC: this.own.uC, ...this.u, ...uniforms } }); }
  prepare(done) { if (this.gone) this.shape = true; if (!this.shape) return; const R = this.env.renderer, old = R.getRenderTarget(); this.fill('fire', FIRE_SHAPE_FS, this.own, {}, done ? 1 : .625); this.shape = false; R.setRenderTarget(old); }
}
