// Water: a flat sheet that carries the map's own picture (the bed seen through the water, worked out by pipeline/maquette),
// with small ripples, the sky mirrored in it and the sun glinting off it.
import { LinearFilter, LinearMipmapLinearFilter, Vector4, WebGLRenderTarget } from 'three';
import { COMMON, GROW, INDIRECT } from './shaders.js';
import { NOISE, brush, noise, paint } from './volumes.js';

const N2 = `float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hash13(vec3(i, 7.)), hash13(vec3(i + vec2(1, 0), 7.)), f.x), mix(hash13(vec3(i + vec2(0, 1), 7.)), hash13(vec3(i + 1., 7.)), f.x), f.y); }`;
// Light on what lies in or on the water, with most of its own tint taken out: under a red evening sun green algae would turn amber, and the eye still knows it is green.
const PLAIN = `vec3 plain(vec3 l){ return mix(l, vec3(dot(l, vec3(.2126, .7152, .0722))), .75); }
// How much of the bed shows: algae floats over it, told by its yellow green, so the net of light below stays hidden there.
float bare(vec3 c){ return smoothstep(.44, .62, c.b / max(c.g, 1e-3)); }`;
const WAVES = /* glsl */`
${N2}
// Small waves from several sides, bent by slow noise so they never line up. xy: slope, z: height, w: how much of them was too
// small for this picture and was left out, which the glint makes up for by spreading wider.
vec4 waves(vec2 p, float px){
  vec4 r = vec4(0.); p += .5 * vec2(n2(p * .55 + uTime * .05), n2(p * .55 + 19. - uTime * .04)) + .16 * vec2(n2(p * 1.9 + 5. + uTime * .11), n2(p * 1.9 + 31. - uTime * .09));
  for (int i = 0; i < 7; i++) {
    float k = float(i), f = 8.5 * exp2(k * .4), a = .5 + k * 2.4 + .6 * sin(k * 5.); vec2 d = vec2(cos(a), sin(a));
    float keep = 1. - smoothstep(.9, 2.4, px * f), w = (.55 + .9 * n2(p * .4 + k * 3.7)) * exp2(-k * .1), t = dot(d, p) * f + k * 1.7 - uTime * 1.5 * exp2(k * .2);
    r.xy += d * cos(t) * w * keep; r.z += sin(t) * w * keep * exp2(-k * .2); r.w += (1. - keep) / 7.;
  }
  return r;
}
// The bright web that light gathered by the ripples draws on the bed.
float web(vec2 p){ p += .12 * vec2(n2(p * 3.1 + uTime * .33), n2(p * 3.1 + 9. - uTime * .29)); float a = 1. - abs(2. * n2(p * 4.3 + uTime * vec2(.23, .17)) - 1.), b = 1. - abs(2. * n2(p * 5.9 + 23. - uTime * vec2(.19, .27)) - 1.); return pow(a, 7.) + .7 * pow(b, 7.); }`;

export const WATER_FS = /* glsl */`
${COMMON}
varying vec3 vW; centroid varying vec3 vN; centroid varying vec4 vC; centroid varying vec2 vUv;
uniform sampler2D tMap, tSky; uniform float uAlpha, uLift; uniform vec3 uRoom; uniform vec2 uLiftC; uniform vec4 uSkyAt;
${INDIRECT}
${PLAIN}
${WAVES}
void main(){
  vec3 V = normalize(cameraPosition - vW); vec2 p = vW.xz; float px = max(length(dFdx(p)), length(dFdy(p)));
  vec4 wv = waves(p, px); vec3 n = normalize(vec3(-wv.x * .05, 1., -wv.y * .05)); float nv = clamp(dot(n, V), 0., 1.);
  // the bed shifts a little under the ripples
  vec3 c = texture2D(tMap, vUv + n.xz * .0035).rgb; c = pow(max(c, 0.), vec3(uLiftC.x)) * uLiftC.y;
  float sky = texture2D(tSky, (vW.xz - uSkyAt.xy) / uSkyAt.z).r, real = step(sky, .9), open = mix(1., smoothstep(.02, .42, sky * 1.275), real);
  float nl = max(uSun.y, 0.), sh = nl > 0. ? sunlight(real, vW, vec3(0., 1., 0.), 1.3, 1.) : 0.;
  vec3 fill = mix(uRoom, ambient(n), open), room = uRoom;
#ifdef BOUNCE
  if (real > .5) { room = indirect(vec3(vW.x, vW.y - uLift, vW.z), vec3(0., 1., 0.)); fill = room; }
#endif
  // light gathered by the crests plays over the bed
  float net = web(p + n.xz * .4) * (1. - smoothstep(.06, .2, px)) * bare(c); vec3 body = c * plain(uSunCol * nl * sh * (.9 + .6 * net) + fill * (1.12 + .3 * net * open));
  float lit = (1. - vC.r) * min(1., uLamp.g * 1.6); body += c * lit * (1.25 + .5 * net); // lamps under the water (vertex colour 0)
  vec3 R = reflect(-V, n); R.y = abs(R.y);
  float s = max(dot(R, uSun), 0.), F = .035 + .62 * pow(1. - nv, 3.);
  // what it mirrors: pale sky low down, deeper overhead, warm near the sun; under a roof only the room
  vec3 low = ambient(normalize(vec3(R.x, .3, R.z))) * 1.5, high = uSkyCol * .7;
  vec3 mirror = mix(room * .8, mix(low, high, smoothstep(.45, 1., R.y)) + uSunCol * .25 * s * s * s, open);
  float glint = pow(s, mix(420., 90., wv.w)) * mix(1.7, .35, wv.w) + pow(s, 40.) * .12;
  vec3 o = mix(body, mirror, F) + uSunCol * glint * sh;
  gl_FragColor = vec4(air(o, vW, cameraPosition), 1.) * uAlpha;
}`;

/* ---- for tablets and phones: the ripples of a map are drawn once into pictures, and only looked up after that ---- */
// A wave that runs is two that stand still, a quarter apart, taken in turn: cos(t - k) = cos t cos k + sin t sin k. So the seven waves are stored as three groups that share a pace,
// r, g: slope, b, a: slope a quarter later, and one look at each makes them all run. Long waves need fewer texels.
// Each mip level is worked out for the pixel size it will be seen at, with the small waves left out just as waves() leaves them out, so the picture fades the same way.
const REACH = 2.7, GROUPS = [[0, 2, 1.61, .03], [2, 4, 2.12, .022], [4, 7, 3, .014]], WAVES_FS = /* glsl */`
precision highp float; uniform vec4 uAt; uniform vec2 uStep, uPick; // uStep: size of a texel here, and of the screen pixel it stands for
${COMMON.slice(COMMON.indexOf('float hash13'), COMMON.indexOf('float vnoise'))}
${N2}
void main(){ vec2 p = uAt.xy + gl_FragCoord.xy * uStep.x; vec4 r = vec4(0.); p += .5 * vec2(n2(p * .55), n2(p * .55 + 19.)) + .16 * vec2(n2(p * 1.9 + 5.), n2(p * 1.9 + 31.));
  for (float k = uPick.x; k < uPick.y; k++) { float f = 8.5 * exp2(k * .4), a = .5 + k * 2.4 + .6 * sin(k * 5.), w = (.55 + .9 * n2(p * .4 + k * 3.7)) * exp2(-k * .1) * (1. - smoothstep(.9, 2.4, uStep.y * f)); vec2 d = vec2(cos(a), sin(a));
    float t = dot(d, p) * f + k * 1.7; r += vec4(d * cos(t), d * sin(t)) * w; }
  gl_FragColor = r / ${(REACH * 2).toFixed(1)} + .5; }`;
export class Waves {
  // box: {min: {x, z}, max: {x, z}}, the water in scene units
  constructor(env, box) {
    this.env = env; const w = this.w = box.max.x - box.min.x, h = this.h = box.max.z - box.min.z;
    this.sets = GROUPS.map(([a, b, pace, texel]) => { const t = Math.max(texel, Math.max(w, h) / Math.min(2048, env.renderer.capabilities.maxTextureSize)), W = Math.max(1, Math.ceil(w / t)), H = Math.max(1, Math.ceil(h / t)), rt = new WebGLRenderTarget(W, H, { minFilter: LinearMipmapLinearFilter, magFilter: LinearFilter, generateMipmaps: false, depthBuffer: false });
      const levels = 1 + Math.floor(Math.log2(Math.max(W, H))); rt.texture.mipmaps = Array.from({ length: levels }, () => ({})); return { rt, t, levels, pick: { value: [a, b] } }; });
    const at = { value: new Vector4(box.min.x, box.min.z, 1 / w, 1 / h) }; this.uniforms = { uWavesAt: at, tNoise: { value: null }, uTime: env.u.light.uTime }; this.sets.forEach((s, i) => { this.uniforms['tWave' + i] = { value: s.rt.texture }; }); this.rebake();
  }
  rebake() {
    const R = this.env.renderer, old = R.getRenderTarget(), at = this.uniforms.uWavesAt; this.uniforms.tNoise.value = noise(this.env);
    for (const { rt, t, levels, pick } of this.sets) { for (let i = 0; i < levels; i++) { const k = 2 ** i, W = Math.max(1, rt.width >> i), H = Math.max(1, rt.height >> i); rt.viewport.set(0, 0, W, H); // a level of an odd size is a little narrower than half, so its texels are a little wider
      paint(R, brush(this.env, 'waves', WAVES_FS, { uAt: at, uPick: pick, uStep: { value: [this.w / W, t * k] } }), rt, i); } rt.viewport.set(0, 0, rt.width, rt.height); }
    R.setRenderTarget(old);
  }
  dispose() { for (const s of this.sets) s.rt.dispose(); }
}
export const WATER_FAST_FS = /* glsl */`
precision highp float; varying vec3 vC; varying vec3 vW; varying vec2 vUv; varying vec2 vL;
uniform vec3 uSun, uSunCol, uSkyCol, uGround, uGlow, uAir, uAirSun, uLamp; uniform vec2 uLiftC; uniform vec4 uSkyAt, uWavesAt; uniform float uHaze, uAlpha, uTime; uniform sampler2D tMap, tSky, tWave0, tWave1, tWave2;
#include_light
${NOISE}
${PLAIN}
vec3 ambient(vec3 n){ float g = .5 + .5 * dot(n, normalize(vec3(uSun.x, .12, uSun.z))); return mix(uGround * .5 + uSkyCol * .32, uSkyCol, smoothstep(-1., .9, n.y)) + uGlow * g * g * g; }
vec2 run(vec4 w, float pace){ float t = uTime * pace; w = w * ${(REACH * 2).toFixed(1)} - ${REACH}; return w.xy * cos(t) + w.zw * sin(t); }
// web() out of the picture of noise
float web(vec2 p){ p += .12 * vec2(noise2(p * 3.1 + uTime * .33).x, noise2(p * 3.1 + 9. - uTime * .29).y); vec2 a = 1. - abs(2. * vec2(noise2(p * 4.3 + uTime * vec2(.23, .17)).x, noise2(p * 5.9 + 23. - uTime * vec2(.19, .27)).y) - 1.), b = a * a; b *= b * b * a; return b.x + .7 * b.y; }
void main(){
  vec3 all, sun; lightAt(vL, all, sun); vec3 fill = max(all - sun, 0.), glare = sun / max(uSun.y, .05); // glare: the sun as it arrives here, shade and all
  vec3 V = normalize(cameraPosition - vW); vec2 p = vW.xz, u = (p - uWavesAt.xy) * uWavesAt.zw; float px = max(length(dFdx(p)), length(dFdy(p)));
  vec2 wv = run(texture2D(tWave0, u), ${GROUPS[0][2]}) + run(texture2D(tWave1, u), ${GROUPS[1][2]}) + run(texture2D(tWave2, u), ${GROUPS[2][2].toFixed(1)}); vec3 n = normalize(vec3(wv * -.05, 1.)).xzy; float nv = clamp(dot(n, V), 0., 1.), net = 1. - smoothstep(.06, .2, px); if (net > 0.) net *= web(p + n.xz * .4);
  float gone = clamp((log2(max(px, 1e-4)) + 5.4) / 3.5, 0., 1.); gone = gone * gone * (3. - 2. * gone); // how many of the small waves are too small to see here
  vec3 c = pow(max(texture2D(tMap, vUv + n.xz * .0035).rgb, 0.), vec3(uLiftC.x)) * uLiftC.y;
  float sky = texture2D(tSky, (p - uSkyAt.xy) / uSkyAt.z).r, open = sky < .9 ? smoothstep(.02, .42, sky * 1.275) : 1.;
  net *= bare(c); vec3 body = c * (plain(sun * (.9 + .6 * net) + fill * (1.12 + .3 * net * open)) + vC.r * min(1., uLamp.g * 1.6) * (1.25 + .5 * net)), R = reflect(-V, n); R.y = abs(R.y); // vC.r: lamps under the water
  float s = max(dot(R, uSun), 0.), F = 1. - nv; F = .035 + .62 * F * F * F;
  vec3 low = ambient(normalize(vec3(R.x, .3, R.z))) * 1.5, mirror = mix(fill * .8, mix(low, uSkyCol * .7, smoothstep(.45, 1., R.y)) + uSunCol * .25 * s * s * s, open);
  float s2 = s * s, s4 = s2 * s2, s8 = s4 * s4, glint = pow(s, mix(420., 90., gone)) * mix(1.7, .35, gone) + s8 * s8 * s8 * s8 * s8 * .12;
  vec3 o = mix(body, mirror, F) + glare * glint;
  if (uHaze > .001) { float l = length(vW - cameraPosition), a = max(-dot(V, uSun), 0.); o = mix(o, mix(uAir, uAirSun, a * a), (1. - exp(-max(l - 2., 0.) * .017)) * uHaze); }
  gl_FragColor = vec4(o, 1.) * uAlpha;
}`;

// Falling water: streaks running down, white where it is thin and where it lands. Vertex colour: how high in the fall, how much water.
export const FALLS_FS = /* glsl */`
${COMMON}
varying vec3 vW; centroid varying vec3 vN; centroid varying vec4 vC;
uniform sampler2D tSky; uniform float uAlpha, uLift; uniform vec3 uRoom; uniform vec4 uSkyAt;
${INDIRECT}
${N2}
void main(){
  vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n; vec2 a = normalize(vec2(-n.z, n.x) + 1e-5); float x = dot(vW.xz, a), y = vW.y - uLift, flat_ = smoothstep(.6, .95, abs(n.y));
  vec2 down = normalize(n.xz + 1e-5), p = mix(vec2(x * 13., y * 1.6 + uTime * 3.6), vec2(x * 9., uTime * 2.4 - dot(vW.xz, down) * 4.), flat_); p.x += .5 * n2(vec2(x * 3., y * 2.2 + uTime * 2.1)); // the streaks run down with the water
  float s = .6 * n2(p) + .4 * n2(p * vec2(2.3, 1.7) + 7.), foam = smoothstep(.42, .78, s + .35 * pow(1. - vC.r, 4.));
  if (vC.g * 1.25 + s * .55 < .5) discard;
  float sky = texture2D(tSky, (vW.xz + n.xz * .22 - uSkyAt.xy) / uSkyAt.z).r, real = step(sky, .9), open = mix(1., smoothstep(.02, .42, sky * 1.275), real);
  float nl = .35 + .65 * max(dot(n, uSun), 0.), sh = sunlight(real, vW, n, 1.3, 1.); vec3 fill = mix(uRoom, ambient(n), open);
#ifdef BOUNCE
  if (real > .5) fill = indirect(vec3(vW.x, vW.y - uLift, vW.z), n);
#endif
  vec3 c = mix(vec3(.20, .33, .35), vec3(.80, .87, .87), foam);
  gl_FragColor = vec4(air(c * (uSunCol * nl * sh + fill * 1.1), vW, cameraPosition), 1.) * uAlpha;
}`;
// Tablets: the soft light is worked out at the corners, the noise comes out of a picture, and the sun is asked for with four looks instead of up to thirty: the foam hides the rest.
const FALLS_FAST_VS = /* glsl */`
precision highp sampler2D; attribute vec4 color; varying vec3 vW; varying vec3 vN, vC; varying vec4 vF; ${GROW}
uniform float uAlpha; uniform sampler2D tSky; uniform vec3 uRoom, uSun, uSunCol, uSkyCol, uGround, uGlow; uniform vec4 uSkyAt;
${COMMON.slice(COMMON.indexOf('vec3 ambient'), COMMON.indexOf('vec3 air('))}
${INDIRECT}
void main(){
  vec4 w = modelMatrix * vec4(position, 1.); w.xyz = grown(w.xyz); vW = w.xyz; vC = color.rgb; vN = mat3(modelMatrix) * normal; gl_Position = projectionMatrix * viewMatrix * w;
  vec3 n = normalize(vN); n *= dot(n, cameraPosition - vW) < 0. ? -1. : 1.; // the side one looks at
  float sky = texture2D(tSky, (vW.xz + n.xz * .22 - uSkyAt.xy) / uSkyAt.z).r, real = step(sky, .9); vF = vec4(mix(uRoom, ambient(n), mix(1., smoothstep(.02, .42, sky * 1.275), real)), real);
#ifdef BOUNCE
  if (real > .5) vF.rgb = indirect(vec3(vW.x, vW.y - uLift, vW.z), n);
#endif
}`, FALLS_FAST_FS = /* glsl */`
precision highp float; precision highp sampler2D; varying vec3 vW; varying vec3 vN, vC; varying vec4 vF;
uniform vec3 uSun, uSunCol, uAir, uAirSun; uniform float uHaze, uAlpha, uLift, uTime; uniform sampler2D tShadow; uniform mat4 uShadowM; uniform vec4 uShadowP;
${NOISE}
${COMMON.slice(COMMON.indexOf('float depthAt'), COMMON.indexOf('float sunlight('))}
${COMMON.slice(COMMON.indexOf('vec3 air('), COMMON.indexOf('}', COMMON.indexOf('vec3 air(')) + 1)}
void main(){
  vec3 n = normalize(vN); if (!gl_FrontFacing) n = -n; vec2 a = normalize(vec2(-n.z, n.x) + 1e-5); float x = dot(vW.xz, a), y = vW.y - uLift, flat_ = smoothstep(.6, .95, abs(n.y));
  vec2 down = normalize(n.xz + 1e-5), p = mix(vec2(x * 13., y * 1.6 + uTime * 3.6), vec2(x * 9., uTime * 2.4 - dot(vW.xz, down) * 4.), flat_); p.x += .5 * noise2(vec2(x * 3., y * 2.2 + uTime * 2.1)).y;
  float s = .6 * noise2(p).x + .4 * noise2(p * vec2(2.3, 1.7) + 7.).x, foam = smoothstep(.42, .78, s + .35 * pow(1. - vC.r, 4.)); if (vC.g * 1.25 + s * .55 < .5) discard;
  vec3 q = (uShadowM * vec4(vW + n * .012, 1.)).xyz * .5 + .5, c = mix(vec3(.20, .33, .35), vec3(.80, .87, .87), foam); float nl = dot(n, uSun), sh = 0., z = q.z - .03 / uShadowP.y, w = .07 / uShadowP.x, k = step(.5, vF.a);
  if (nl > .02) { if (q.x <= 0. || q.y <= 0. || q.x >= 1. || q.y >= 1.) sh = 1.; else sh = .25 * (step(z, depthAt(q.xy + vec2(w, w * .4), k)) + step(z, depthAt(q.xy + vec2(-w * .4, w), k)) + step(z, depthAt(q.xy - vec2(w, w * .4), k)) + step(z, depthAt(q.xy + vec2(w * .4, -w), k))); }
  gl_FragColor = vec4(air(c * (uSunCol * (.35 + .65 * max(nl, 0.)) * sh + vF.rgb * 1.1), vW, cameraPosition), 1.) * uAlpha;
}`;
export function fallsFast(mat, env) { mat.vertexShader = FALLS_FAST_VS; mat.fragmentShader = env.finish(FALLS_FAST_FS, false); mat.uniforms.tNoise = { value: noise(env) }; }
