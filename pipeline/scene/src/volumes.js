// Smoke and fire for tablets and phones: the same clouds as SMOKE_FS and FIRE_FS in shaders.js, but worked out ahead instead of once per pixel.
// The shape is stored as a stack of level slices laid out side by side in one flat picture (a sheet). Each texel holds its own slice and the one above,
// so one read gives a point anywhere between them, where a 3D texture costs these chips two. The light is stored the same way, coarser.
// Everything is kept in plain 8 bit channels (two of them for a distance), so it works without any float extension.
// What moves: the bumps of a smoke are one endless block of noise that slides through the smooth cloud, its light is renewed a few slices a frame;
// a fire is small and quick, so its tongues are worked out again for every frame, out of a small picture of noise.
import { BoxGeometry, Color, DepthTexture, Matrix4, Mesh, NoBlending, NearestFilter, LinearFilter, LinearMipmapLinearFilter, OrthographicCamera, PlaneGeometry, RedFormat, RepeatWrapping, Scene, ShaderMaterial, UnsignedIntType, Vector3, Vector4, WebGLRenderTarget } from 'three';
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

// Noise out of a picture of 32 by 32 cells that repeats. r, g: two fields, b, a: the same two one layer further, so noise3 finds both of its layers in a single read.
const NOISE_FS = /* glsl */`
precision highp float; float hash(vec2 p, float k){ vec3 q = fract(vec3(mod(p, 32.), k) * .1031); q += dot(q, q.zyx + 31.32); return fract((q.x + q.y) * q.z); }
float cell(vec2 p, float k){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hash(i, k), hash(i + vec2(1, 0), k), f.x), mix(hash(i + vec2(0, 1), k), hash(i + 1., k), f.x), f.y); }
void main(){ vec2 p = gl_FragCoord.xy / 8., q = p + vec2(13., 7.); gl_FragColor = vec4(cell(p, 7.), cell(p, 23.), cell(q, 7.), cell(q, 23.)); }`;
export const NOISE = /* glsl */`
uniform sampler2D tNoise;
vec2 noise2(vec2 p){ return texture2D(tNoise, p / 32.).rg; }
vec2 noise3(vec3 p){ float i = floor(p.z), f = p.z - i; vec4 v = textureLod(tNoise, (p.xy + mod(i * vec2(13., 7.), 32.)) / 32., 0.); return mix(v.rg, v.ba, f * f * (3. - 2. * f)); }`;
// A picture all effects share, for as long as the studio lasts. It is drawn again when a lost context took it.
const lost = (env, t) => !env.renderer.properties.get(t.texture).__webglTexture;
function shared(env, key, w, h, o, fs, uniforms) {
  const kit = kits.get(env.renderer) || kits.set(env.renderer, {}).get(env.renderer), t = kit['=' + key] ||= new WebGLRenderTarget(w, h, { minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false, depthBuffer: false, ...o });
  if (lost(env, t)) { const R = env.renderer, old = R.getRenderTarget(); paint(R, brush(env, key, fs, uniforms), t); R.setRenderTarget(old); } return t.texture;
}
export const noise = env => shared(env, 'noise', 256, 256, { wrapS: RepeatWrapping, wrapT: RepeatWrapping, minFilter: LinearMipmapLinearFilter, generateMipmaps: true }, NOISE_FS, {});

// uGrid: texels along a slice, slices, slices in a row, 1 / size of the sheet. spot: the middle of a texel, k slices further up
const SHEET = /* glsl */`
uniform vec3 uBoxA, uBoxS; uniform vec4 uGrid;
vec3 spot(float k){ vec2 t = floor(gl_FragCoord.xy / uGrid.x), u = gl_FragCoord.xy - t * uGrid.x; return uBoxA + uBoxS * vec3(u.x / uGrid.x, (min(t.x + t.y * uGrid.z + k, uGrid.y - 1.) + .5) / uGrid.y, u.y / uGrid.x); }
vec2 split(float v){ v = clamp(v, 0., 1.) * 255.; return vec2(floor(v) / 255., fract(v)); }`;
// A stored shape at a point of its box (0..1).
const LOOK = /* glsl */`
uniform sampler2D tVol; uniform vec4 uGrid; uniform vec3 uBoxA, uBoxS;
vec4 pairAt(vec3 q, out float k){ float y = clamp(q.y * uGrid.y - .5, 0., uGrid.y - 1.), i = min(floor(y), uGrid.y - 2.), r = floor(i / uGrid.z);
  k = y - i; return textureLod(tVol, (clamp(q.xz * uGrid.x, .5, uGrid.x - .5) + uGrid.x * vec2(i - r * uGrid.z, r)) * uGrid.w, 0.); }`;

// The smooth cloud. Its bumps are added where it is read.
const SMOKE_SHAPE_FS = /* glsl */`
precision highp float; uniform vec4 uPuff[PUFFS];
${SHEET}
float base(vec3 p){ float d = 1e3; for (int i = 0; i < PUFFS; i++) { vec4 b = uPuff[i]; if (b.w < .01) continue; float e = length(p - b.xyz) - b.w; float h = max(.24 - abs(d - e), 0.) / .24; d = min(d, e) - h * h * .06; } return d; }
void main(){ gl_FragColor = vec4(split((base(spot(0.)) + .8) / 1.5), split((base(spot(1.)) + .8) / 1.5)); }`;
// The bumps: rough() of SMOKE_FS in a block that repeats after ten of its units (3.2 of the scene, so a cloud hardly meets the same bump twice). Each slice has a border of one texel.
const ROUGH = { n: 96, h: 64, row: 8, unit: 10 }, ROUGH_FS = /* glsl */`
precision highp float; float hash(vec3 p, float n){ p = fract(mod(p, n) * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float vn(vec3 p, float n){ vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); vec2 o = vec2(0, 1);
  return mix(mix(mix(hash(i, n), hash(i + o.yxx, n), f.x), mix(hash(i + o.xyx, n), hash(i + o.yyx, n), f.x), f.y), mix(mix(hash(i + o.xxy, n), hash(i + o.yxy, n), f.x), mix(hash(i + o.xyy, n), hash(i + o.yyy, n), f.x), f.y), f.z); }
float rough(vec3 q){ return (vn(q * 8., 8.) - .5) * .30 + (vn(q * 19. + 4., 19.) - .5) * .11 + (vn(q * 43., 43.) - .5) * .022; }
vec2 split(float v){ v = clamp(v, 0., 1.) * 255.; return vec2(floor(v) / 255., fract(v)); }
void main(){ vec2 t = floor(gl_FragCoord.xy / 98.), u = (gl_FragCoord.xy - t * 98. - 1.) / 96.; float y = t.x + t.y * 8. + .5; gl_FragColor = vec4(split(rough(vec3(u.x, y / 64., u.y)) / .44 + .5), split(rough(vec3(u.x, (y + 1.) / 64., u.y)) / .44 + .5)); }`;
const rough = env => shared(env, 'rough', 784, 784, {}, ROUGH_FS, {});
// uDrift: where the block of bumps has slid to
const DIST = /* glsl */`uniform sampler2D tRough; uniform vec3 uDrift;
float dist(vec3 q){ float k; vec4 v = pairAt(q, k); float d = mix(v.x + v.y / 255., v.z + v.w / 255., k) * 1.5 - .8; if (d > .35 || d < -.5) return d;
  vec3 r = fract((uBoxA + q * uBoxS) * .31 + uDrift); float y = r.y * 64. - .5, i = floor(y); k = y - i; i = mod(i, 64.); float w = floor(i / 8.); v = textureLod(tRough, (r.xz * 96. + 1. + 98. * vec2(i - w * 8., w)) / 784., 0.);
  return d + (mix(v.x + v.y / 255., v.z + v.w / 255., k) - .5) * .44; }`;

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
uniform vec3 uSun, uSunCol, uAir, uAirSun; uniform float uHaze, uA; uniform mat4 uVP; uniform sampler2D tLit, tLit2; uniform float uMix; uniform vec4 uGrid2;
${LOOK}
${DIST}
vec4 lit(sampler2D tLit, vec3 q){ float y = clamp(q.y * uGrid2.y - .5, 0., uGrid2.y - 1.), i = min(floor(y), uGrid2.y - 2.), r = floor(i / uGrid2.z), s = floor((i + 1.) / uGrid2.z); vec2 u = clamp(q.xz * uGrid2.x, .5, uGrid2.x - .5);
  return mix(texture2D(tLit, (u + uGrid2.x * vec2(i - r * uGrid2.z, r)) * uGrid2.w), texture2D(tLit, (u + uGrid2.x * vec2(i + 1. - s * uGrid2.z, s)) * uGrid2.w), y - i); }
void main(){
  vec3 ro = cameraPosition, rd = normalize(vW - ro), k = 1. / (rd + 1e-6), a3 = (uBoxA - ro) * k, b3 = a3 + uBoxS * k, lo = min(a3, b3), hi = max(a3, b3);
  float t = max(max(lo.x, lo.y), max(lo.z, .02)), T = min(min(hi.x, hi.y), hi.z), best = 1e3, bt = t, d; if (T <= t) discard;
  vec3 q0 = (ro - uBoxA) / uBoxS, dq = rd / uBoxS;
  for (int i = 0; i < STEPS; i++) { d = dist(q0 + dq * t); if (d < best) { best = d; bt = t; } if (d < .006) break; t += max(d * .72, .012); if (t > T) break; }
  float a = best < .006 ? 1. : 1. - smoothstep(0., .10, best); a *= a * uA; if (a < .01) discard;
  vec3 p = ro + rd * bt, q = q0 + dq * bt, e = .05 / uBoxS; vec2 s = vec2(1., -1.);
  vec3 n = normalize(s.xyy * dist(q + e * s.xyy) + s.yyx * dist(q + e * s.yyx) + s.yxy * dist(q + e * s.yxy) + s.xxx * dist(q + e));
  vec4 v = lit(tLit, q); if (uMix > 0.) v = mix(v, lit(tLit2, q), uMix); float nl = dot(n, uSun), edge = 1. - max(dot(n, -rd), 0.);
  // thin edges let the sun through, strongest when you look toward it
  vec3 L = v.rgb * v.rgb * 3. + uSunCol * v.a * (smoothstep(-.6, 1., nl) * .95 + edge * edge * edge * smoothstep(-.35, .7, nl) * (.3 + .7 * max(dot(rd, uSun), 0.)));
  vec3 c = vec3(.97, .975, .985) * L; if (uHaze > .001) { float w = max(dot(rd, uSun), 0.); c = mix(c, mix(uAir, uAirSun, w * w), (1. - exp(-max(bt - 2., 0.) * .017)) * uHaze); }
  vec4 cp = uVP * vec4(p, 1.); gl_FragDepth = clamp(cp.z / cp.w * .5 + .5, 0., 1.);
  gl_FragColor = vec4(c, 1.) * a;
}`;

// Fire. First what stands still in it, seen from above. r: the floor, g: how strong it burns there, b: the rim of the pool, where it thins out over a few texels so that its edge is smooth.
const PLAN_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform vec3 uC; uniform float uK, uSize, uRad; uniform sampler2D tHigh; uniform vec3 uBoxS;
${COMMON.slice(COMMON.indexOf('float hash13'), COMMON.indexOf('vec3 ambient'))}
void main(){
  vec2 q = (gl_FragCoord.xy / 128. - .5) * uBoxS.xz, p = q + uC.xz; float r = length(q) / uRad, f = texelFetch(tHigh, ivec2((vec2(p.x, -p.y) / uSize + .5) * 2048.), 0).r - uC.y;
  float edge = r + (vnoise(vec3(q * 2.6, 3.)) - .5) * .5, body = 1. - smoothstep(uK * .55, uK * .98, edge);
  float rim = clamp(.5 + (uK * .98 - edge) * 7., 0., 1.); if (r > 1.15 || abs(f) > .55) body = rim = 0.;
  gl_FragColor = vec4(f / 1.1 + .5, body > 0. ? max(body * (1. - .5 * r), .004) : 0., rim, 1.); }`;
// How high the tongues over a spot reach, for a point y above the floor: they lean, and thin out as they rise.
const TONGUE = /* glsl */`
uniform float uTime; ${NOISE}
float tongue(vec2 q, float y, float over, float burn){ vec2 w = q + (noise3(vec3(q * 3., y * 2. - uTime * 2.6)) - .5) * over * .7;
  float t = smoothstep(.28, .8, noise3(vec3(w * 7.5, 1. + uTime * 1.9)).x * .6 + noise3(vec3(w * 15., 4. + uTime * 3.4)).y * .4); return .03 + burn * 1.1 * (.05 + .80 * t * t); }`;
// r, g: how high the fire reaches here and one slice up (its root, for finer steps where it is low), b: the floor.
const FIRE_SHAPE_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform vec3 uC; uniform sampler2D tPlan;
${SHEET}
${TONGUE}
void main(){ vec3 p = spot(0.) - uC; vec3 m = texelFetch(tPlan, ivec2(mod(gl_FragCoord.xy, uGrid.x)), 0).rgb; float f = (m.x - .5) * 1.1, s = uBoxS.y / uGrid.y, o = p.y - f; vec2 H = vec2(0.);
  if (m.y > 0.) { H = vec2(.03 + m.y * .1); if (o > -s * 2. && o < .1 + m.y) H = vec2(tongue(p.xz, p.y + uC.y, o, m.y), tongue(p.xz, p.y + uC.y + s, o + s, m.y)); } // nothing burns higher than that, or under the floor
  else H = vec2(.03); gl_FragColor = vec4(m.z < 1. ? min(sqrt(H), .18 * m.z) : sqrt(H), m.x, 1.); }`;
// How high the fire reaches in every block of 4 by 4 columns, 0..1 of the box.
const FIRE_TOPS_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform sampler2D tVol; uniform vec3 uBoxS; uniform vec4 uGrid;
void main(){ vec2 b = gl_FragCoord.xy * 4.; float top = 0.;
  for (float i = uGrid.y - 1.; i >= 0. && top == 0.; i--) { float r = floor(i / uGrid.z), y = (i + .5) / uGrid.y * uBoxS.y - .5; vec2 o = uGrid.x * vec2(i - r * uGrid.z, r) + b;
    for (int k = 0; k < 4; k++) { vec3 v = textureLod(tVol, (o + vec2(k & 1, k >> 1) * 2. - 1.) * uGrid.w, 0.).rgb; if (v.x > .1 && y - (v.z - .5) * 1.1 < v.x * v.x * 1.15) top = i + 1.5; } }
  gl_FragColor = vec4(top / uGrid.y, 0., 0., 1.); }`;
// How far it is from a point to the nearest fire, up to three blocks: that much can be skipped at once. r: in this slice, g: in the next.
const FIRE_FREE_FS = /* glsl */`
precision highp float; precision highp sampler2D; uniform sampler2D tTops; uniform vec3 uBoxS;
void main(){
  ivec2 p = ivec2(gl_FragCoord.xy), c = p % 32; float w = uBoxS.x / 32.; vec2 y = (float(p.x / 32 + p.y / 32 * 4) + vec2(.5, 1.5)) / 16., best = vec2(1.);
  for (int j = -3; j <= 3; j++) for (int i = -3; i <= 3; i++) { ivec2 b = c + ivec2(i, j); if (b.x < 0 || b.y < 0 || b.x > 31 || b.y > 31) continue; float top = texelFetch(tTops, b, 0).r; if (top <= 0.) continue;
    vec2 o = max(abs(vec2(i, j)) - .5, 0.) * w, h = max(y - top, 0.) * uBoxS.y; best = min(best, sqrt(dot(o, o) + h * h)); }
  gl_FragColor = vec4(min(best, w * 3.) / .3, 0., 1.); }`;
const FIRE_DRAW_FS = /* glsl */`
precision highp float; precision highp sampler2D; varying vec3 vW; uniform vec3 uC, uCol, uCol2; uniform float uA, uFrame; uniform mat4 uVP;
uniform sampler2D tFree;
${LOOK}
// how far the tongue over this spot still reaches above it, and how high it is from the floor. Their ratio is the depth in the fire, 0 at its skin and 1 at the floor.
vec2 look(vec3 q){ float k; vec4 v = pairAt(q, k); float H = mix(v.x, v.y, k); return H < .09 ? vec2(-.05, .03) : vec2(H * H - (q.y * uBoxS.y - .5 - (v.z - .5) * 1.1), H * H); }
// the way that is surely free
float free(vec3 q){ float y = clamp(q.y * 16. - .5, 0., 15.), i = min(floor(y), 14.), r = floor(i / 4.); vec2 v = textureLod(tFree, (clamp(q.xz * 32., .5, 31.5) + 32. * vec2(i - r * 4., r)) / 128., 0.).rg; return mix(v.x, v.y, y - i) * .3 - .045; }
// How much fire lies between two looks: the sum of smoothstep(0., .4, d) over d, so that long steps show no layers.
float thick(float d){ float u = clamp(d * 2.5, 0., 1.); return .4 * u * u * u * (1. - u * .5) + max(d - .4, 0.); }
void main(){
  vec3 ro = cameraPosition, rd = normalize(vW - ro), k = 1. / (rd + 1e-6), a3 = (uBoxA - ro) * k, b3 = a3 + uBoxS * k, lo = min(a3, b3), hi = max(a3, b3);
  float t = max(max(lo.x, lo.y), max(lo.z, .02)), T = min(min(hi.x, hi.y), hi.z), A = 0., z = -1., z1 = -1.; if (T <= t) discard;
  // every pixel starts a little further or nearer: the tip of a tongue is thinner than a step, and would show them as stripes
  float w = 0., j = .028 * fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))) + uFrame * .61803399); t += j; vec3 q0 = (ro - uBoxA) / uBoxS, dq = rd / uBoxS, C = vec3(0.); vec2 v0 = look(q0 + dq * t), v;
  for (int i = 0; i < STEPS; i++) { float dt = .028;
    if (v0.x < -.04 && w < .5) { float f = free(q0 + dq * t) - j; if (f > .03) { t += f; v0 = vec2(-.05, .03); if (t > T) break; continue; } w = 3.; } // close to the fire there is nothing to gain from asking at every step
    w--; t += dt; v = look(q0 + dq * t); float d0 = v0.x / v0.y, d = v.x / v.y, a = t - dt, l = dt, m = 0.; // a, l: where the fire in this step begins, and how long it lasts
    // a step that goes in or comes out counts only from where it crosses the skin, else thin fire would show the steps as rings
    if (d0 > 0. && d > 0.) m = abs(d - d0) < .01 ? smoothstep(0., .4, d) : (thick(d) - thick(d0)) / (d - d0); else if (d > 0.) { l *= v.x / (v.x - v0.x); a = t - l; m = thick(d) / d; } else if (d0 > 0.) { l *= v0.x / (v0.x - v.x); m = thick(d0) / d0; } v0 = v;
    if (m > .001) { float al = 1. - exp(-m * l * 13.), y = (ro.y + rd.y * (a + l * .5) - uC.y) * 2., A0 = A; vec3 col = mix(uCol * vec3(.34, .26, .24), uCol, smoothstep(.02, .30, y)); col = mix(col, uCol2, smoothstep(.34, 1., y) * .85); C += (1. - A) * al * col; A += (1. - A) * al; if (z1 < 0.) z1 = a + l * .5; if (z < 0. && A > .25) z = a + l * (.25 - A0) / (A - A0); if (A > .97) break; }
    if (t > T) break; }
  A *= uA; if (A < .01) discard; if (z < 0.) z = z1; // thin fire stands where it begins, not behind the wall it licks
  vec4 cp = uVP * vec4(ro + rd * z, 1.); gl_FragDepth = clamp(cp.z / cp.w * .5 + .5, 0., 1.);
  gl_FragColor = vec4(C * uA, A);
}`;

// A shape in a box of the world and everything needed to draw it. n: texels along a side, h: slices.
class Volume {
  constructor(env, min, max, n, h, row) {
    this.env = env; const w = n * row; this.targets = []; this.rt = this.target(w, w);
    this.u = { tVol: U(this.rt.texture), uGrid: U(new Vector4(n, h, row, 1 / w)), uBoxA: U(min), uBoxS: U(max.clone().sub(min)) }; this.shape = true; // what has to be worked out again
    this.geo = new BoxGeometry(...this.u.uBoxS.value.toArray()); this.centre = min.clone().add(max).multiplyScalar(.5);
  }
  target(w, h, o) { const t = new WebGLRenderTarget(w, h, { minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false, depthBuffer: false, ...o }); this.targets.push(t); return t; }
  // after a lost context the textures are gone and everything is worked out again
  get gone() { return lost(this.env, this.rt); }
  get now() { return this.env.u.light.uTime.value; }
  dispose() { for (const t of this.targets) t.dispose(); this.geo.dispose(); }
}

const FRESH = .6, LN = 48, LH = 36; // seconds in which the light of a smoke is renewed once, and the size of its sheet
export class SmokeVolume extends Volume {
  // puffs: where they end up, [{p, r}], from: where they all start. at: the storey it lies on.
  constructor(env, puffs, from, c, floor, at, uP) {
    const a = from.clone(), b = from.clone(); for (const f of puffs) { a.min(f.p.clone().subScalar(f.r)); b.max(f.p.clone().addScalar(f.r)); }
    super(env, a.subScalar(.26), b.addScalar(.26), 48, 40, 8); this.at = at; this.uP = uP; this.pack = new Float32Array(uP.length * 4); this.light = true; this.uFloor = U(floor); this.uC = U(c);
    // three sheets of light: one fades into the next while the third is being filled
    this.lit = [0, 1, 2].map(() => this.target(LN * 6, LN * 6)); this.t0 = 0; this.done = 0; Object.assign(this.u, { tLit: U(null), tLit2: U(null), uMix: U(0), uGrid2: U(new Vector4(LN, LH, 6, 1 / (LN * 6))), tRough: U(null), uDrift: U(new Vector3()) });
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
  drift(t, to) { const c = this.uC.value, f = (x, v) => { x = (x * 7 + v * t) / ROUGH.unit; return x - Math.floor(x); }; return to.set(f(c.x, .07), f(c.y, -.16), f(c.z, .05)); }
  // Fills slices from..to of a sheet with the light of moment t.
  fill(sheet, t, from = 0, to = LH) {
    const { env, at, uC } = this, R = env.renderer, { tVol, uGrid, uBoxA, uBoxS, uGrid2, tRough } = this.u, m = brush(env, at.bounce ? 'lightB' : 'light', SMOKE_LIGHT_FS, { ...env.u.light, ...at.bounce, tVol, uGrid, uBoxA, uBoxS, uGrid2, tRough, uDrift: U(this.drift(t, this.then ||= new Vector3())), uC, uFloor: this.uFloor, uRoom: env.u.room, tSky: at.tSky, uSkyAt: at.skyAt, tWalls: U(this.sh.depthTexture), uWallsM: this.uWallsM }, { ...env.defines, WALLS: WALLS.toFixed(1), ...(at.bounce && { BOUNCE: 1 }) });
    sheet.scissorTest = to - from < LH; if (!sheet.scissorTest) return paint(R, m, sheet);
    for (let i = from; i < to;) { const n = Math.min(to - i, 6 - i % 6); sheet.scissor.set(i % 6 * LN, Math.floor(i / 6) * LN, n * LN, LN); paint(R, m, sheet); i += n; }
  }
  prepare() {
    const { env, u, lit } = this, R = env.renderer, old = R.getRenderTarget(), t = this.now; if (this.gone) { this.shape = this.light = true; this.seen = ''; } this.walls(); u.tRough.value = rough(env); this.drift(t, u.uDrift.value);
    if (this.shape) { this.uP.forEach((v, i) => v.toArray(this.pack, i * 4)); paint(R, brush(env, 'smoke', SMOKE_SHAPE_FS, { uPuff: U(this.pack), uGrid: u.uGrid, uBoxA: u.uBoxA, uBoxS: u.uBoxS }, { PUFFS: this.uP.length }), this.rt); this.light = true; }
    if (this.light || t < this.t0 || t > this.t0 + FRESH * 1.5) { this.fill(lit[0], t); this.t0 = t; this.done = 0; this.fades = false; } // all at once, when it has changed for another reason than time
    else if (t > this.t0) { // each sheet holds the light of the moment at which it will have faded in, so it never lags behind the bumps
      const k = (t - this.t0) / FRESH, want = Math.min(LH, Math.ceil(k * LH)); if (want > this.done) { this.fill(lit[2], this.t0 + FRESH * 2, this.done, want); this.done = want; }
      if (k >= 1) { if (this.fades) lit.push(lit.shift()); else [lit[1], lit[2]] = [lit[2], lit[1]]; this.fades = true; this.t0 += FRESH; this.done = 0; }
    }
    u.tLit.value = lit[0].texture; u.tLit2.value = lit[1].texture; u.uMix.value = this.fades ? Math.max(0, (t - this.t0) / FRESH) : 0; this.shape = this.light = false; R.setRenderTarget(old);
  }
}
export class FireVolume extends Volume {
  constructor(env, c, rad, at) {
    super(env, new Vector3(-rad * 1.15, -.5, -rad * 1.15).add(c), new Vector3(rad * 1.15, .85, rad * 1.15).add(c), 128, 24, 6); this.own = { uC: U(c), uK: U(0), uRad: U(rad), uSize: at.size, tHigh: at.tHigh };
    const sharp = { minFilter: NearestFilter, magFilter: NearestFilter }; this.plan = this.target(128, 128, sharp); this.tops = this.target(32, 32, { ...sharp, format: RedFormat }); this.free = this.target(128, 128); this.u.tFree = U(this.free.texture);
  }
  material(vs, o, uniforms) { return new ShaderMaterial({ vertexShader: vs, fragmentShader: this.env.finish ? this.env.finish(FIRE_DRAW_FS) : FIRE_DRAW_FS, defines: { STEPS: 70 }, ...o, uniforms: { uVP: this.env.u.vp, uC: this.own.uC, uFrame: this.env.u.light.uFrame, ...this.u, ...uniforms } }); }
  prepare() {
    const { env, own, u: { tVol, uGrid, uBoxA, uBoxS } } = this, t = this.now; if (this.gone) this.shape = true; if (!this.shape && t === this.at) return; const R = env.renderer, old = R.getRenderTarget();
    if (this.shape) paint(R, brush(env, 'plan', PLAN_FS, { ...own, uBoxS }), this.plan);
    paint(R, brush(env, 'fire', FIRE_SHAPE_FS, { uC: own.uC, tPlan: U(this.plan.texture), tNoise: U(noise(env)), uTime: U(t), uGrid, uBoxA, uBoxS }), this.rt);
    paint(R, brush(env, 'tops', FIRE_TOPS_FS, { tVol, uGrid, uBoxS }), this.tops); paint(R, brush(env, 'free', FIRE_FREE_FS, { tTops: U(this.tops.texture), uBoxS }), this.free); this.shape = false; this.at = t; R.setRenderTarget(old);
  }
}
