// Water: a flat sheet that carries the map's own picture (the bed seen through the water, worked out by pipeline/maquette),
// with small ripples, the sky mirrored in it and the sun glinting off it.
import { LinearFilter, LinearMipmapLinearFilter, Vector4, WebGLRenderTarget } from 'three';
import { COMMON, INDIRECT } from './shaders.js';
import { brush, paint } from './volumes.js';

const N2 = `float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); return mix(mix(hash13(vec3(i, 7.)), hash13(vec3(i + vec2(1, 0), 7.)), f.x), mix(hash13(vec3(i + vec2(0, 1), 7.)), hash13(vec3(i + 1., 7.)), f.x), f.y); }`;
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
  float net = web(p + n.xz * .4) * (1. - smoothstep(.06, .2, px)); vec3 body = c * (uSunCol * nl * sh * (.85 + .9 * net) + fill * (1.12 + .38 * net * open));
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

/* ---- for tablets and phones: the ripples of a map are drawn once into a picture, and only looked up after that ---- */
// Each mip level is worked out for the pixel size it will be seen at, with the small waves left out just as waves() leaves them out, so the picture fades the same way.
// r, g: slope, b: the bright web, already shifted by the ripple over it.
const REACH = 5.5, WAVES_FS = /* glsl */`
precision highp float; uniform float uTime; uniform vec4 uAt; uniform vec2 uStep; // uStep: size of a texel here, and of the screen pixel it stands for
${COMMON.slice(COMMON.indexOf('float hash13'), COMMON.indexOf('float vnoise'))}
${WAVES}
void main(){ vec2 p = uAt.xy + gl_FragCoord.xy * uStep.x; vec4 w = waves(p, uStep.y); vec3 n = normalize(vec3(-w.x * .05, 1., -w.y * .05));
  gl_FragColor = vec4(w.xy / ${(REACH * 2).toFixed(1)} + .5, sqrt(web(p + n.xz * .4) * (1. - smoothstep(.06, .2, uStep.y)) / 1.7), 1.); }`;
export class Waves {
  // box: {min: {x, z}, max: {x, z}}, the water in scene units
  constructor(env, box) {
    this.env = env; const w = box.max.x - box.min.x, h = box.max.z - box.min.z, t = this.texel = Math.max(.01, Math.max(w, h) / Math.min(2048, env.renderer.capabilities.maxTextureSize)), W = Math.max(1, Math.ceil(w / t)), H = Math.max(1, Math.ceil(h / t));
    // ten bits a channel: eight would show as steps in the glints
    this.rt = new WebGLRenderTarget(W, H, { type: 'UNSIGNED_INT_2_10_10_10_REV', internalFormat: 'RGB10_A2', minFilter: LinearMipmapLinearFilter, magFilter: LinearFilter, generateMipmaps: false, depthBuffer: false });
    this.levels = 1 + Math.floor(Math.log2(Math.max(W, H))); this.rt.texture.mipmaps = Array.from({ length: this.levels }, () => ({}));
    this.uniforms = { tWaves: { value: this.rt.texture }, uWavesAt: { value: new Vector4(box.min.x, box.min.z, 1 / (W * t), 1 / (H * t)) } }; this.rebake();
  }
  rebake() {
    const R = this.env.renderer, old = R.getRenderTarget(), { rt } = this, at = this.uniforms.uWavesAt;
    for (let i = 0; i < this.levels; i++) { const k = 2 ** i, W = Math.max(1, rt.width >> i), H = Math.max(1, rt.height >> i); rt.viewport.set(0, 0, W, H); // a level of an odd size is a little narrower than half, so its texels are a little wider
      paint(R, brush(this.env, 'waves', WAVES_FS, { uAt: at, uStep: { value: [this.texel * rt.width / W, this.texel * k] } }), rt, i); }
    rt.viewport.set(0, 0, rt.width, rt.height); R.setRenderTarget(old);
  }
  dispose() { this.rt.dispose(); }
}
export const WATER_FAST_FS = /* glsl */`
precision highp float; varying vec3 vW; varying vec2 vUv; varying vec2 vL;
uniform vec3 uSun, uSunCol, uSkyCol, uGround, uGlow, uAir, uAirSun; uniform vec2 uLiftC; uniform vec4 uSkyAt, uWavesAt; uniform float uHaze, uAlpha; uniform sampler2D tMap, tSky, tWaves;
#include_light
vec3 ambient(vec3 n){ float g = .5 + .5 * dot(n, normalize(vec3(uSun.x, .12, uSun.z))); return mix(uGround * .5 + uSkyCol * .32, uSkyCol, smoothstep(-1., .9, n.y)) + uGlow * g * g * g; }
void main(){
  vec3 all, sun; lightAt(vL, all, sun); vec3 fill = max(all - sun, 0.), glare = sun / max(uSun.y, .05); // glare: the sun as it arrives here, shade and all
  vec3 V = normalize(cameraPosition - vW); vec2 p = vW.xz; float px = max(length(dFdx(p)), length(dFdy(p)));
  vec3 wv = texture2D(tWaves, (p - uWavesAt.xy) * uWavesAt.zw).rgb; vec3 n = normalize(vec3((.5 - wv.xy) * ${(REACH * .1).toFixed(3)}, 1.)).xzy; float nv = clamp(dot(n, V), 0., 1.), net = wv.z * wv.z * 1.7;
  float gone = clamp((log2(max(px, 1e-4)) + 5.4) / 3.5, 0., 1.); gone = gone * gone * (3. - 2. * gone); // how many of the small waves are too small to see here
  vec3 c = pow(max(texture2D(tMap, vUv + n.xz * .0035).rgb, 0.), vec3(uLiftC.x)) * uLiftC.y;
  float sky = texture2D(tSky, (p - uSkyAt.xy) / uSkyAt.z).r, open = sky < .9 ? smoothstep(.02, .42, sky * 1.275) : 1.;
  vec3 body = c * (sun * (.85 + .9 * net) + fill * (1.12 + .38 * net * open)), R = reflect(-V, n); R.y = abs(R.y);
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
