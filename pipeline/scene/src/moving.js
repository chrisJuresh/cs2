// What is always in the air somewhere on a map: rain through broken roofs, drips, steam, the mist under a waterfall, dust in the light.
// One instanced draw for each storey. Every piece knows its own rhythm and finds its place from the time alone, so nothing is worked out on the processor.
import { BufferAttribute, DoubleSide, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, ShaderMaterial } from 'three';
import { COMMON, GROW, INDIRECT } from './shaders.js';
import { PM, rnd } from './throws.js';
import { S } from './util.js';
import { NOISE, noise } from './volumes.js';

const KIND = { steam: 0, rain: 1, drip: 1, ring: 2, dust: 3, mist: 0 };
export const AIR_VS = /* glsl */`
attribute vec4 aP, aK, aD; varying vec2 vQ, vO; varying vec3 vW; varying vec4 vI; varying float vA;
uniform float uTime; uniform vec2 uView; ${GROW}
float h1(float n){ return fract(sin(n) * 43758.5453); }
void main(){
  float t = uTime * aK.z + aK.y, id = floor(t), k = aK.x; t -= id; vQ = position.xy; vec3 c = aP.xyz, r = vec3(viewMatrix[0].x, viewMatrix[1].x, viewMatrix[2].x), u = vec3(viewMatrix[0].y, viewMatrix[1].y, viewMatrix[2].y), p; float a = 1.;
  // rain lands somewhere else each time; the ring it leaves asks for the same spot
  vec2 j = vec2(h1(id * 1.37 + aK.y * 91.), h1(id * 2.11 + aK.y * 57.)) * 2. - 1.;
  if (k == 1. || k == 2.) { c.xz += vec2(aD.x, aD.y) * j.x + vec2(-aD.y, aD.x) * j.y * aD.z; }
  vO = c.xz; float far = length(cameraPosition - c), px = 2. * far / (projectionMatrix[1][1] * uView.y);
  if (k == 1.) { float f = t / .8; c.y += aP.w * (1. - f * (.55 + .45 * f)); float w = max(.005, px * .55); p = c + r * position.x * w + vec3(0., 1., 0.) * position.y * (.05 + .09 * f); a = step(f, 1.) * smoothstep(0., .16, f) * .5 * min(1., .005 / w + .45); }
  else if (k == 2.) { float f = (t - .8) / .2, w = .015 + .085 * f; p = c + vec3(position.x * w, .014, position.y * w); a = step(0., f) * (1. - f) * (1. - f) * .6; }
  else if (k == 3.) { vec3 s = vec3(h1(aK.y * 13.), h1(aK.y * 29.), h1(aK.y * 47.)) * 6.28; c += vec3(sin(uTime * .11 + s.x), sin(uTime * .07 + s.y) * .6, cos(uTime * .09 + s.z)) * .22; float w = max(.008, px * .8); p = c + (r * position.x + u * position.y) * w; a = (.25 + .75 * pow(.5 + .5 * sin(uTime * .5 + s.z), 2.)) * .5; }
  else { float q = 1. - (1. - t) * (1. - t); c.y += aP.w * q; c.xz += aD.xy * q + (j * .05) * q; float w = aK.w * (.34 + .66 * q), b = aK.y * 40. + uTime * .12 * (h1(aK.y * 7.) - .5); p = c + (r * (position.x * cos(b) - position.y * sin(b)) + u * (position.x * sin(b) + position.y * cos(b))) * w; a = smoothstep(0., .18, t) * (1. - t) * sqrt(1. - t) * aD.w; }
  vA = a; vW = p; vI = vec4(k, t, aK.y * 17. + id, aP.y); vec3 g = grown(p); gl_Position = projectionMatrix * viewMatrix * vec4(g, 1.); if (a < .003) gl_Position = vec4(2., 2., 2., 1.);
}`;
export const AIR_FS = /* glsl */`
${COMMON}
varying vec2 vQ, vO; varying vec3 vW; varying vec4 vI; varying float vA; uniform float uAlpha; uniform sampler2D tSky; uniform vec4 uSkyAt; uniform vec3 uRoom;
${INDIRECT}
void main(){
  float d = length(vQ), a = vA; if (vI.x != 1. && d > 1.) discard;
  if (vI.x == 1.) a *= (1. - abs(vQ.x)) * smoothstep(-1., .6, vQ.y) * (1. - smoothstep(.7, 1., vQ.y)) * 1.6; // brightest towards its head
  else if (vI.x == 2.) a *= smoothstep(.55, .85, d) * (1. - smoothstep(.85, 1., d));
  else if (vI.x == 3.) a *= (1. - d) * (1. - d);
  else { float n = vnoise(vec3(vQ * 1.6, vI.z)) * .65 + vnoise(vec3(vQ * 3.7, vI.z + 5.)) * .35; a *= (1. - d * d) * (1. - d * d) * smoothstep(.15, .75, n + .18) * smoothstep(0., .22, vW.y - vI.w); }
  if (a < .003) discard;
  vec3 o = vec3(vO.x, vW.y, vO.y); vec2 q = (vO - uSkyAt.xy) / uSkyAt.z; float sky = texture2D(tSky, q).r, open = sky < .9 ? smoothstep(.02, .42, sky * 1.275) : 1.;
  vec3 s = (uShadowM * vec4(vW, 1.)).xyz * .5 + .5; float sun = s.x > 0. && s.y > 0. && s.x < 1. && s.y < 1. ? step(s.z, depthAt(s.xy, step(sky, .9))) : 1.;
  vec3 L = mix(uRoom, ambient(vec3(0., 1., 0.)), open);
#ifdef BOUNCE
  if (sky < .9) L = indirect(o, vec3(0., 1., 0.)); // lit as the place it comes from, also where it drifts past a wall
#endif
  L += uSunCol * sun * (vI.x == 3. ? .9 : .45); if (vI.x == 1. || vI.x == 2.) L = L * 1.5 + .05 * uSkyCol;
  gl_FragColor = vec4(L * vec3(.95, .975, 1.), 1.) * a * uAlpha;
}`;

// Tablets: each piece is lit as the one place it comes from, so that is worked out at its four corners; only the sun is asked for at each pixel, with one look.
const part = (a, b) => COMMON.slice(COMMON.indexOf(a), COMMON.indexOf(b));
const AIR_FAST_VS = AIR_VS.replace('void main(){', /* glsl */`
precision highp sampler2D; varying vec3 vL; varying float vOpen; uniform sampler2D tSky; uniform vec4 uSkyAt; uniform vec3 uRoom, uSun, uSunCol, uSkyCol, uGround, uGlow;
${part('vec3 ambient', 'vec3 air(')}
${INDIRECT}
void main(){`).replace(/\}$/, /* glsl */`
  float sky = texture2D(tSky, (vO - uSkyAt.xy) / uSkyAt.z).r; vOpen = step(sky, .9); vL = mix(uRoom, ambient(vec3(0., 1., 0.)), sky < .9 ? smoothstep(.02, .42, sky * 1.275) : 1.);
#ifdef BOUNCE
  if (sky < .9) vL = indirect(vec3(vO.x, c.y, vO.y), vec3(0., 1., 0.));
#endif
  if (k == 1. || k == 2.) vL = vL * 1.5 + .05 * uSkyCol;
}`);
const AIR_FAST_FS = /* glsl */`
precision highp float; precision highp sampler2D; varying vec2 vQ, vO; varying vec3 vW, vL; varying vec4 vI; varying float vA, vOpen; uniform float uAlpha; uniform vec3 uSunCol; uniform sampler2D tShadow; uniform mat4 uShadowM;
${NOISE}
${part('float depthAt', 'float sunlight(')}
void main(){
  float d = length(vQ), a = vA, k = floor(vI.x + .5); if (k != 1. && d > 1.) discard;
  if (k == 1.) a *= (1. - abs(vQ.x)) * smoothstep(-1., .6, vQ.y) * (1. - smoothstep(.7, 1., vQ.y)) * 1.6;
  else if (k == 2.) a *= smoothstep(.55, .85, d) * (1. - smoothstep(.85, 1., d));
  else if (k == 3.) a *= (1. - d) * (1. - d);
  else { float n = noise2(vQ * 1.6 + floor(vI.z) * vec2(5., 11.) + 3.).x * .65 + noise2(vQ * 3.7 + floor(vI.z) * vec2(9., 4.)).y * .35; a *= (1. - d * d) * (1. - d * d) * smoothstep(.15, .75, n + .18) * smoothstep(0., .22, vW.y - vI.w); }
  if (a < .003) discard;
  vec3 s = (uShadowM * vec4(vW, 1.)).xyz * .5 + .5; float sun = s.x > 0. && s.y > 0. && s.x < 1. && s.y < 1. ? step(s.z, depthAt(s.xy, vOpen)) : 1.;
  vec3 L = (vL + uSunCol * sun * (k == 3. ? .9 : k == 0. ? .45 : .675)) * vec3(.95, .975, 1.); float m = max(L.r, max(L.g, L.b));
  // finish() holds back each colour that is too bright by itself, which turns steam in a low sun green. Held back together here first, and the bright ones undone, so that it comes out with its own colour
  if (m > .72) { float t = (.72 + .28 * (1. - exp((.72 - m) / .28))) / m; L *= t; a *= .5 + .5 / t; L = mix(L, .72 - .28 * log(max(1. - (L - .72) / .28, .004)), step(.72, L)); }
  gl_FragColor = vec4(L, 1.) * a * uAlpha;
}`;

// list: [kind, how many, x, y, z, reach along, reach across, turn, height, size], in the game's units
export function airborne(list, off, uniforms, defines, own, env) {
  const P = [], K = [], D = [], r = rnd(11);
  for (const [kind, n, x, y, z, a, b, turn, high, size] of list) {
    const X = x * S + off.x, Y = z * S + off.y, Z = -y * S + off.z, t = turn * Math.PI / 180, cx = Math.cos(t), cz = -Math.sin(t), k = KIND[kind];
    for (let i = 0; i < n; i++) {
      const ph = (i + r()) / n;
      if (k === 1) { const fall = kind === 'drip' ? .28 + r() * .3 : 1.25 + r() * .5; for (const q of [1, KIND.ring]) { P.push(X, Y, Z, high * S); K.push(q, ph * 7.3, fall, 1); D.push(cx * a * S, cz * a * S, b / a, 0); } }
      else if (k === 3) { const u = r() * 2 - 1, v = r() * 2 - 1; P.push(X + u * a * S, Y + (.12 + r() * .88) * high * S, Z + v * b * S, 0); K.push(k, r() * 9, 0, 1); D.push(0, 0, 0, 1); }
      else { const u = r() * 2 - 1, v = r() * 2 - 1, mist = kind === 'mist'; P.push(X + u * a * S, Y, Z + v * b * S, high * S); K.push(0, ph, mist ? .3 : .13, size * S * (.8 + r() * .4)); D.push(cx * .12 + .06 * (r() - .5), cz * .12 + .06 * (r() - .5), 0, mist ? .34 : .3); }
    }
  }
  const g = own(new InstancedBufferGeometry()); g.setAttribute('position', new BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.instanceCount = P.length / 4;
  for (const [n, v] of [['aP', P], ['aK', K], ['aD', D]]) g.setAttribute(n, new InstancedBufferAttribute(new Float32Array(v), 4));
  const m = new Mesh(g, own(new ShaderMaterial({ vertexShader: env?.fast ? AIR_FAST_VS : AIR_VS, fragmentShader: env?.fast ? env.finish(AIR_FAST_FS) : AIR_FS, defines, ...PM, depthWrite: false, side: DoubleSide, uniforms: env?.fast ? { ...uniforms, tNoise: { value: noise(env) } } : uniforms }))); m.frustumCulled = false; m.renderOrder = 16; return m;
}
