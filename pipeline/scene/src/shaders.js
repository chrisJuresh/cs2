// Shared GLSL. Everything works in linear colour and writes premultiplied alpha.
export const COMMON = /* glsl */`
precision highp float;
precision highp sampler2D;
uniform vec3 uSun, uSunCol, uSkyCol, uGround, uGlow, uAir, uAirSun; uniform float uHaze, uTime; // uTime: seconds, standing still for people who asked for less motion
uniform sampler2D tShadow; // two maps side by side, so a pixel only ever reads one: left the model as it stands, right the real map with its full walls, roofs and ceilings
uniform mat4 uShadowM, uShadowV;
uniform vec4 uShadowP; // x: world width of the shadow map, y: depth range, z: softness (tangent), w: 1/resolution
uniform float uFrame;
float ign(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(.06711056, .00583715))) + uFrame * .61803399); } // golden steps, so a resting picture averages out evenly
vec2 vogel(float i, float n, float r){ float a = i * 2.39996323 + r * 6.2831853; return sqrt((i + fract(.5 + uFrame * .75487767)) / n) * vec2(cos(a), sin(a)); } // other rings in every frame
// nothing in the way is further than anything, also for ground beyond the reach of the shadow picture
float depthAt(vec2 u, float real){ float d = textureLod(tShadow, vec2((clamp(u.x, 0., .9999) + real) * .5, u.y), 0.).r; return d < 1. ? d : 9.; }
// Soft shadow that is sharp at the contact and widens with distance to the caster, like a large studio light.
float sunlight(float real, vec3 wp, vec3 n, float reach, float spread){
  float nz = dot(n, uSun);
  if (nz <= .02) return 0.;
  vec4 q = uShadowM * vec4(wp + n * .012, 1.);
  vec3 s = q.xyz * .5 + .5;
  if (s.x <= 0. || s.y <= 0. || s.x >= 1. || s.y >= 1.) return 1.;
  vec3 nl = (uShadowV * vec4(n, 0.)).xyz;
  vec2 slope = nl.xy / max(nl.z, .18) * uShadowP.x / uShadowP.y;
  float r = ign(gl_FragCoord.xy), z = s.z - .012 / uShadowP.y;
  float R = reach / uShadowP.x, sum = 0., cnt = 0.;
  for (int i = 0; i < BLOCK; i++) {
    vec2 o = vogel(float(i), float(BLOCK), r) * R; o *= length(o) / R * .8 + .2;
    float d = depthAt(s.xy + o, real), k = z + dot(slope, o);
    if (d < k - .0004) { sum += d; cnt += 1.; }
  }
  if (cnt < .5) return 1.; if (cnt > float(BLOCK) - .5) return 0.; // all clear, or deep in the shade
  float w = clamp((z - sum / cnt) * uShadowP.y * uShadowP.z * spread, .02, reach) / uShadowP.x;
  w = max(w, uShadowP.w * 1.2);
  float lit = 0.;
  for (int i = 0; i < FILTER; i++) {
    vec2 o = vogel(float(i), float(FILTER), r) * w;
    lit += step(z + dot(slope, o) - .0004, depthAt(s.xy + o, real));
  }
  return lit / float(FILTER);
}
// Is a point inside a smoke cloud (centre c) in the sun of the real map? Asked where the ray leaves the cloud, so the cloud does not shade itself twice.
float cleared(vec3 p, vec3 c){
  vec3 o = p - c; float b = dot(o, uSun), t = -b + sqrt(max(b * b - dot(o, o) + 4.2, 0.)); vec3 s = (uShadowM * vec4(p + uSun * max(t, 0.), 1.)).xyz * .5 + .5;
  if (s.x <= 0. || s.y <= 0. || s.x >= 1. || s.y >= 1.) return 1.; float r = ign(gl_FragCoord.xy), k = 0.;
  for (int i = 0; i < 6; i++) k += step(s.z, depthAt(s.xy + vogel(float(i), 6., r) * .4 / uShadowP.x, 1.)); return k / 6.;
}
float hash13(vec3 p){ p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
float vnoise(vec3 p){
  vec3 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(mix(hash13(i), hash13(i + vec3(1,0,0)), f.x), mix(hash13(i + vec3(0,1,0)), hash13(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(hash13(i + vec3(0,0,1)), hash13(i + vec3(1,0,1)), f.x), mix(hash13(i + vec3(0,1,1)), hash13(i + vec3(1,1,1)), f.x), f.y), f.z);
}
// Sky fill from above, light bounced off the coloured ground from below, and the bright horizon around a low sun from the side.
vec3 ambient(vec3 n){
  float g = .5 + .5 * dot(n, normalize(vec3(uSun.x, .12, uSun.z)));
  return mix(uGround * .5 + uSkyCol * .32, uSkyCol, smoothstep(-1., .9, n.y)) + uGlow * g * g * g;
}
// Air between the eye and a surface, brighter when you look toward the sun. Only in first person, where distances are real.
vec3 air(vec3 c, vec3 wp, vec3 eye){
  if (uHaze < .001) return c; vec3 d = wp - eye; float l = length(d), s = max(dot(d / l, uSun), 0.);
  return mix(c, mix(uAir, uAirSun, s * s), (1. - exp(-max(l - 2., 0.) * .017)) * uHaze);
}
`;

export const GROW = /* glsl */`
uniform float uLift; uniform vec2 uSkirt;
// The upper storey stands on the ground: the foot of its skirt (below uSkirt.x) reaches down, and draws back up when it is lifted off.
vec3 grown(vec3 w){ if (w.y < uSkirt.x) w.y *= uSkirt.y; w.y = max(w.y, 0.) + uLift; return w; }`;

export const INDIRECT = /* glsl */`
#ifdef BOUNCE
// Light followed through the whole real map in advance (pipeline/maquette/bounce.py): sky, sunlight off its surroundings for the sun of either side, and the map's lamps.
uniform sampler2D tUp, tSide; uniform vec2 uFloorAt; // height of the lowest floor, and from there to the highest
 uniform vec4 uRange; uniform vec3 uTurn, uLamp; // uTurn: how far the sun stands on the CT and on the T side; z: strength of what comes off walls and floors
vec3 stored(sampler2D t, vec2 u, vec2 cell, vec2 grid, float px){ u = clamp(u, .5 / px, 1. - .5 / px); vec3 v = texture2D(t, (u + cell) / grid).rgb; return v * v; }
vec3 sidelight(vec2 u, float term, vec3 n, float high){
  vec2 k = n.xz * n.xz; float a = n.x > 0. ? 0. : 1., b = n.z > 0. ? 3. : 2.; // the pictures hold east, west, north, south; south is +z here
  vec3 lo = stored(tSide, u, vec2(a, term), vec2(8., 5.), 256.) * k.x + stored(tSide, u, vec2(b, term), vec2(8., 5.), 256.) * k.y, hi = stored(tSide, u, vec2(a + 4., term), vec2(8., 5.), 256.) * k.x + stored(tSide, u, vec2(b + 4., term), vec2(8., 5.), 256.) * k.y;
  return mix(lo, hi, high) / max(k.x + k.y, 1e-4);
}
vec3 indirect(vec3 wp, vec3 n){
  vec2 u = (wp.xz + n.xz * .3 - uSkyAt.xy) / uSkyAt.z; float up = smoothstep(.15, .85, abs(n.y)), high = 0.; if (up < 1.) high = smoothstep(.34, 1.04, wp.y - uFloorAt.x - uFloorAt.y * texture2D(tSide, (clamp(u, .002, .998) + vec2(0., 4.)) / vec2(8., 5.)).r); vec3 s = vec3(0.), c = s, t = s, l = s;
  if (up > 0.) { s = stored(tUp, u, vec2(0., 0.), vec2(2.), 512.) * up; c = stored(tUp, u, vec2(1., 0.), vec2(2.), 512.) * up; t = stored(tUp, u, vec2(0., 1.), vec2(2.), 512.) * up; l = stored(tUp, u, vec2(1., 1.), vec2(2.), 512.) * up; }
  if (up < 1.) { float k = 1. - up; s += sidelight(u, 0., n, high) * k; c += sidelight(u, 1., n, high) * k; t += sidelight(u, 2., n, high) * k; l += sidelight(u, 3., n, high) * k; }
  float g = .5 + .5 * dot(n, normalize(vec3(uSun.x, .12, uSun.z)));
  return s * uRange.x * (uSkyCol * 1.3 + uGlow * g * g * g) + (c * uRange.y * uTurn.x + t * uRange.z * uTurn.y) * uSunCol * uTurn.z + l * uRange.w * uLamp;
}
#endif`;

const WIND = /* glsl */`  // a light wind: gusts pass over the map, and every leaf trembles a little by itself. Not while a storey fades, which is drawn depth first
#ifdef LEAVES
  float gust = .55 + .45 * sin(uTime * .47 + w.x * .31 + w.z * .23), q = w.x * 2.1 + w.z * 1.7;
  w.xyz += step(.999, uAlpha) * gust * (vec3(.9, .15, .5) * .017 * sin(uTime * 1.5 + q) + vec3(sin(uTime * 4.1 + w.x * 37.), sin(uTime * 3.7 + w.z * 41.), cos(uTime * 4.4 + w.y * 43.)) * .0055);
#endif
#ifdef SWAY
  float up = clamp(w.y - uLift - uFoot, 0., 1.3), q = w.x * 1.3 + w.z * 1.1;
  w.xyz += step(.999, uAlpha) * up * up * (vec3(.07, 0., .03) * sin(uTime * .9 + q) + vec3(-.02, .012, .05) * sin(uTime * 1.43 + q * 1.7));
#endif
`;
export const MODEL_VS = /* glsl */`
attribute vec4 color;
varying vec3 vW; centroid varying vec3 vN; centroid varying vec4 vC; centroid varying vec2 vUv;
${GROW}
uniform mat3 uUvM; uniform float uTime, uAlpha, uFoot;
void main(){
  vec4 w = modelMatrix * vec4(position, 1.); w.xyz = grown(w.xyz);
${WIND}  vW = w.xyz; vN = mat3(modelMatrix) * normal; vC = color; vUv = (uUvM * vec3(uv, 1.)).xy;
  gl_Position = projectionMatrix * viewMatrix * w;
}`;

// what shines by itself: bulbs, lit signs, screens, lampshades
export const GLOW_VS = /* glsl */`
attribute vec4 color; centroid varying vec3 vC; varying vec3 vW;
${GROW}
void main(){ vec4 w = modelMatrix * vec4(position, 1.); w.xyz = grown(w.xyz); vW = w.xyz; vC = color.rgb; gl_Position = projectionMatrix * viewMatrix * w; }`;
// past the edge of a thin piece its colour runs off to infinity, which shows as a white dot even through a wall drawn over it
export const GLOW_FS = /* glsl */`
centroid varying vec3 vC; varying vec3 vW; uniform float uAlpha; uniform vec3 uLamp;
void main(){ vec3 c = clamp(vC, 0., 1.); c *= c; float l = max(c.r, max(c.g, c.b)); gl_FragColor = vec4(mix(c, vec3(l), .12 * l) * (1.5 + 1.1 * l) * min(1., uLamp.g * 1.6), 1.) * uAlpha; }`;

// The soft light around a lamp. aL: place and reach. aS0-2: the flat sides around it, as the direction towards the lamp and how far off they are.
export const HALO_VS = /* glsl */`
attribute vec4 aL, aS0, aS1, aS2; attribute vec3 aC; varying vec3 vC, vX; flat varying vec4 vL, vS0, vS1, vS2; varying vec2 vP; flat varying float vR; uniform vec2 uView;
${GROW}
void main(){ vec3 c = grown((modelMatrix * vec4(aL.xyz, 1.)).xyz); vL = vec4(c, aL.w); vC = aC; vS0 = aS0; vS1 = aS1; vS2 = aS2;
  vX = c + (vec3(viewMatrix[0].x, viewMatrix[1].x, viewMatrix[2].x) * position.x + vec3(viewMatrix[0].y, viewMatrix[1].y, viewMatrix[2].y) * position.y) * aL.w; gl_Position = projectionMatrix * viewMatrix * vec4(vX, 1.); vR = aL.w * .5 * uView.y * projectionMatrix[1][1] / gl_Position.w; vP = position.xy * vR; }`; // vR: reach in pixels
// Every ray shines by how close it comes to the lamp before it meets a wall, floor or table. So the glow lies on them as a pool of light, instead of being sliced off where they begin. Real floors are never quite flat, so it may reach a little way through what is in front, but never through a wall.
export const HALO_FS = /* glsl */`
varying vec3 vC, vX; flat varying vec4 vL, vS0, vS1, vS2; varying vec2 vP; flat varying float vR; uniform float uAlpha; uniform vec3 uLamp; uniform mat4 uVP;
void meet(vec4 s, vec3 d, inout float t){ float h = dot(s.xyz, vX - vL.xyz) + s.w, f = dot(s.xyz, d); if (s.w > 0. && h < 0. && f < -.02) t = min(t, -h / f); }
void behind(vec4 s, vec3 d, vec3 p, inout float k, inout float b){ float h = dot(s.xyz, p - vL.xyz) + s.w, f = dot(s.xyz, d); if (s.w <= 0. || f < -.02) return; k *= smoothstep(-.015, 0., h); b = min(b, max(h, 0.) / max(f, .02)); } // a side seen from its back: no light past it
void main(){ vec3 d = vX - cameraPosition; float l = length(d), t = 0., k = 1., b = .18; d /= l; meet(vS0, d, t); meet(vS1, d, t); meet(vS2, d, t); if (t < .1 - l) discard;
  vec3 p = vX + d * t; behind(vS0, d, p, k, b); behind(vS1, d, p, k, b); behind(vS2, d, p, k, b); float a = max(0., 1. - length(p - vL.xyz) / vL.w) * k; if (a < .01) discard; vec4 q = uVP * vec4(p - d * b, 1.); gl_FragDepth = clamp(q.z / q.w * .5 + .5, 0., 1.);
  float far = 0.;
#ifdef FAST // from far away a bulb is smaller than a pixel. The computer's picture still shows its full strength, because it keeps light brighter than white; here the halo carries it
  far = exp(-dot(vP, vP) / 2.) * 1.5 * (1. - smoothstep(20., 65., vR)) * k;
#endif
  gl_FragColor = vec4((vC * vC * a * a * a * .5 + (vC * .5 + .5) * far) * min(1., uLamp.g * 1.6) * uAlpha, 0.); }`;

// Candle flames. They keep their size and brightness and only lean a little, slowly, each by itself. aF: foot and height
export const FLAME_VS = /* glsl */`
attribute vec4 aF; varying vec2 vQ; uniform float uTime; uniform vec2 uView;
${GROW}
void main(){ vec3 c = grown((modelMatrix * vec4(aF.xyz, 1.)).xyz), r = vec3(viewMatrix[0].x, viewMatrix[1].x, viewMatrix[2].x), u = vec3(0., .8, 0.) + vec3(viewMatrix[0].y, viewMatrix[1].y, viewMatrix[2].y) * .45;
  float q = aF.x * 37. + aF.z * 61., y = position.y * .5 + .5, h = max(aF.w, 6. * length(cameraPosition - c) / (projectionMatrix[1][1] * uView.y)), lean = .6 * sin(uTime * 1.1 + q) + .4 * sin(uTime * 2.3 + q * 1.7); vQ = vec2(position.x, y);
  c += (r * (position.x * .3 + lean * y * y * .16) + u * y * (1. + .04 * sin(uTime * 1.7 + q * 2.3))) * h; c += normalize(cameraPosition - c) * .03; gl_Position = projectionMatrix * viewMatrix * vec4(c, 1.); }`;
export const FLAME_FS = /* glsl */`
varying vec2 vQ; uniform float uAlpha; uniform vec3 uLamp;
void main(){ float y = clamp(vQ.y, 0., 1.), w = 1.45 * pow(y, .45) * pow(1. - y, .8), d = abs(vQ.x) / max(w, 1e-3), a = (1. - smoothstep(.6, 1., d)) * smoothstep(0., .2, y); if (a < .004) discard;
  vec3 c = mix(vec3(1., .36, .05), vec3(1., .86, .56), smoothstep(.08, .42, y) * (1. - .75 * d * d)); gl_FragColor = vec4(c * 1.7 * min(1., uLamp.g * 1.6), 1.) * a * uAlpha; }`;

export const MODEL_FS = /* glsl */`
${COMMON}
varying vec3 vW; centroid varying vec3 vN; centroid varying vec4 vC; centroid varying vec2 vUv;
uniform sampler2D tMap, tHigh; uniform float uHasMap, uAlpha, uPlaster, uSat, uSize, uLift, uLow, uTall, uRim;
uniform vec3 uTint, uRoom; uniform vec2 uLiftC; uniform sampler2D tSky; uniform vec4 uSkyAt; uniform float uCapped;
${INDIRECT}
void main(){
  vec3 n = vN;
#ifdef STORE
  if (dot(n, n) < 1e-6) n = vec3(0., 1., 0.); n = normalize(n); vec3 c = vec3(1.); // only the light: the colour is added when the map is drawn
#else
  if (dot(n, n) < 1e-6) n = cross(dFdx(vW), dFdy(vW)); n = normalize(n);
  vec3 c = clamp(vC.rgb, 0., 1.);
  if (uHasMap > .5) c = texture2D(tMap, vUv).rgb;
  c = mix(vec3(dot(c, vec3(.2126, .7152, .0722))) * vec3(1.03, 1., .955), c, uSat);
  if (uPlaster < .01) c = pow(max(c, 0.), vec3(uLiftC.x)) * uLiftC.y; // floors and props carry the picture, so they are lifted
  // but white floors are held back, so white lines still read on them
  if (uPlaster < .01) { float l = dot(c, vec3(.2126, .7152, .0722)); c *= min(1., (.56 + (l - .56) * .45) / max(l, .56)); }
  c = mix(c, uTint, uPlaster);
#endif
  // a trace of grain so big flat areas read as material
  c *= .985 + .03 * vnoise(vW * 9.);
  // cut tops catch a fine line of light along their edges, so the plan reads
  float rim = 0.;
  if (uRim > .01 && n.y > .8) {
    vec2 u = vec2(vW.x, -vW.z) / uSize + .5; float y = vW.y - uLift - .3, r = .055 / uSize;
    for (int i = 0; i < 8; i++) { float a = float(i) * .7853982; rim += step(texture2D(tHigh, u + r * vec2(cos(a), sin(a))).r, y); }
    rim = smoothstep(0., 3., rim);
  }
  float ao = clamp(vC.a, 0., 1.); ao = mix(ao, ao * ao, .5);
  // tSky: how much sky this spot sees in the real map, 1 where the model ends. Cut tops and the outside are the model itself.
  float sky = uCapped > .5 ? 1. : texture2D(tSky, (vW.xz + n.xz * .22 - uSkyAt.xy) / uSkyAt.z).r; if (uPlaster > .5) sky = max(sky, texture2D(tSky, (vW.xz + n.xz * .42 - uSkyAt.xy) / uSkyAt.z).r * step(.9, texture2D(tSky, (vW.xz + n.xz * .42 - uSkyAt.xy) / uSkyAt.z).r)); float real = step(sky, .9);
  float open = mix(1., smoothstep(.02, .42, sky * 1.275), real);
  float nl = max(dot(n, uSun), 0.);
#ifdef LEAVES
  nl = mix(nl, .55, .45); // the sun shines through leaves
#endif
  float sh = nl > 0. ? sunlight(real, vW, n, 1.3, 1.) : 0.;
  // open shade: walls facing the camera still get a little shape from the light direction
  vec3 fill = ambient(n) * (1. + .22 * dot(n, normalize(vec3(uSun.x, 0., -uSun.z))));
  fill = mix(uRoom * (.72 + .28 * n.y), fill, open); // under a roof there is no sky, only what the rooms give back
  fill *= mix(1., mix(uLow, 1., smoothstep(-.2, uTall, vW.y - uLift)), 1. - smoothstep(.2, .7, abs(n.y)));
#ifdef BOUNCE
  if (real > .5) fill = mix(indirect(vec3(vW.x, vW.y - uLift, vW.z), n) * mix(1., mix(uLow, 1., smoothstep(-.2, uTall, vW.y - uLift)), uPlaster * (1. - smoothstep(.2, .7, abs(n.y)))), fill, smoothstep(.85, .9, sky));
#endif
  vec3 L = uSunCol * nl * sh * mix(ao, 1., .6) + fill * ao;
#ifdef STORE
  float e = 1. + uRim * rim; gl_FragColor = vec4(max(c * L * e, 1e-4), c.r * e * nl * sh * mix(ao, 1., .6)); // a: the part that is straight from the sun, so a smoke can still shade it
  // never c *= 1. + uRim * rim: an Adreno 750 (OnePlus 13R) then makes everything 0, and the map is black
#else
  gl_FragColor = vec4(air(c * L * (1. + uRim * rim), vW, cameraPosition), 1.) * uAlpha;
#endif
}`;

/* ---- stored light, for tablets and phones (light.js) ---- */
export const TILES = 8;
export const STORE_VS = /* glsl */`
attribute vec4 color; attribute vec2 aL; varying vec3 vW; centroid varying vec3 vN; centroid varying vec4 vC; centroid varying vec2 vUv; uniform vec2 uSkirt; uniform vec4 uTile; // where the tile starts, width of the atlas, width of the tile
void main(){ vec4 w = modelMatrix * vec4(position.xyz, 1.); w.y = w.y < uSkirt.x ? 0. : max(w.y, 0.); vW = w.xyz; vN = mat3(modelMatrix) * normal; vC = color; vUv = vec2(0.); gl_Position = vec4((aL * uTile.z * (65535. / 65536.) - uTile.xy) / uTile.w * 2. - 1., 0., 1.); }`;
// From a tile into the atlas: as square roots, which suit eight bits, with every piece grown by two texels so that nothing dark shows at its edge.
export const KEEP_FS = /* glsl */`
precision highp float; uniform highp sampler2D tSrc; uniform vec2 uAt;
float h(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
void main(){
  ivec2 p = ivec2(gl_FragCoord.xy - uAt); vec4 c = texelFetch(tSrc, p, 0); bool had = c.r > 0.;
  // texels no triangle covers take the light of the nearest that has some, ring by ring.
  for (int r = 1; r <= 4 && c.r <= 0.; r++) { vec4 s = vec4(0.); float n = 0.; for (int y = -r; y <= r; y++) for (int x = -r; x <= r; x += abs(y) == r ? 1 : 2 * r) { vec4 q = texelFetch(tSrc, p + ivec2(x, y), 0); if (q.r > 0.) { float w = 1. / float(x * x + y * y); s += q * w; n += w; } } if (n > 0.) c = s / n; }
  if (had) { // the grain that is left in soft shadows, smoothed between neighbours that are nearly alike; real edges stay
    vec4 s = vec4(0.), m = vec4(0.); float n = 0., k = 0.; for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) { vec4 q = texelFetch(tSrc, p + ivec2(x, y), 0); if (q.r > 0.) { m += q; k += 1.; } } float l = dot(m.rgb, vec3(1. / k));
    for (int y = -3; y <= 3; y++) for (int x = -3; x <= 3; x++) { vec4 q = texelFetch(tSrc, p + ivec2(x, y), 0); if (q.r <= 0.) continue; float d = (dot(q.rgb, vec3(1.)) - l) / (l + .05), w = exp(-float(x * x + y * y) / 5. - d * d * 4.); s += q * w; n += w; } if (n > .01) c = s / n; }
  gl_FragColor = clamp(sqrt(c * vec4(vec3(.25), 1.)) + (h(gl_FragCoord.xy) - .5) / 255., 0., 1.);
}`;
// The same for the studio floor, where every spot is used.
export const KEEP_FLOOR_FS = /* glsl */`
precision highp float; uniform highp sampler2D tSrc;
void main(){
  ivec2 p = ivec2(gl_FragCoord.xy), top = textureSize(tSrc, 0) - 1; vec4 m = vec4(0.), s = vec4(0.); float n = 0.;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) m += texelFetch(tSrc, clamp(p + ivec2(x, y), ivec2(0), top), 0) / 9.;
  for (int y = -3; y <= 3; y++) for (int x = -3; x <= 3; x++) { vec4 q = texelFetch(tSrc, clamp(p + ivec2(x, y), ivec2(0), top), 0), d = q - m; float w = exp(-float(x * x + y * y) / 5. - dot(d, d) * 9.); s += q * w; n += w; }
  gl_FragColor = s / n;
}`;
// The shadow and the contact shade on the studio floor.
export const FLOOR_STORE_FS = /* glsl */`
${COMMON}
varying vec2 vUv; uniform sampler2D tContact; uniform vec4 uContact, uAt;
void main(){
  vec3 w = vec3(uAt.x + (vUv.x - .5) * uAt.z, 0., uAt.y + (vUv.y - .5) * uAt.z); vec2 c = (w.xz - uContact.xy) / uContact.z + .5;
  vec2 ct = (c.x > 0. && c.y > 0. && c.x < 1. && c.y < 1.) ? texture2D(tContact, vec2(c.x, 1. - c.y)).rg : vec2(0.); float edge = 1. - smoothstep(.75, 1., max(abs(c.x - .5), abs(c.y - .5)) * 2.);
  gl_FragColor = vec4(sunlight(0., w, vec3(0., 1., 0.), 6., 3.2), 1. - (1. - ct.r * .6 * edge) * (1. - ct.g * .6 * edge), 0., 1.);
}`;
// What a drawn part asks for its light. all: everything, sun: the part of it that comes straight from the sun.
export const LIGHT_AT = /* glsl */`
uniform sampler2D tLA, tLB; uniform float uLK, uLit; uniform vec3 uSunA, uSunB;
void lightAt(highp vec2 l, out vec3 all, out vec3 sun){
  vec4 a = texture2D(tLA, l); a *= a; all = a.rgb * 4.; sun = uSunA * a.a;
  if (uLK > 0.) { vec4 b = texture2D(tLB, l); b *= b; all = mix(all, b.rgb * 4., uLK); sun = mix(sun, uSunB * b.a, uLK); }
  all = (all - sun) * uLit; sun *= uLit * uLit; all += sun;
}
// A smoke comes and goes, so its shadow is not in the store. It has a small shadow map of its own, and only the ground behind it along the sun pays for it.
uniform highp sampler2D tCast; uniform highp mat4 uCastM; uniform highp vec2 uCastP; uniform float uCast; // uCastP: width and depth of that map
float shaded(highp vec3 w){
  if (uCast < .01) return 1.; highp vec3 s = (uCastM * vec4(w, 1.)).xyz * .5 + .5; if (s.x < 0. || s.y < 0. || s.x > 1. || s.y > 1.) return 1.;
  highp float r = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) * 6.2831853, z = s.z - .06 / uCastP.y, sum = 0., n = 0.;
  for (int i = 0; i < 8; i++) { highp float a = float(i) * 2.39996323 + r, d = textureLod(tCast, s.xy + sqrt((float(i) + .5) / 8.) * .6 / uCastP.x * vec2(cos(a), sin(a)), 0.).r; if (d < z) { sum += d; n += 1.; } }
  if (n < .5) return 1.; highp float R = clamp((z - sum / n) * uCastP.y * .19, .04, .9) / uCastP.x, k = 0.;
  for (int i = 0; i < 12; i++) { highp float a = float(i) * 2.39996323 + r; k += step(z, textureLod(tCast, s.xy + sqrt((float(i) + .5) / 12.) * R * vec2(cos(a), sin(a)), 0.).r); }
  return mix(1., k / 12., uCast);
}`;
export const DRAW_VS = /* glsl */`
attribute vec4 color; attribute vec2 aL; varying vec3 vC; varying highp vec3 vW; varying highp vec2 vUv, vL; uniform mat3 uUvM; uniform vec2 uLiftC; uniform float uTime, uAlpha, uFoot;
${GROW}
void main(){
  vec4 w = modelMatrix * vec4(position.xyz, 1.); w.xyz = grown(w.xyz);
${WIND}  vW = w.xyz; vL = aL * (65535. / 65536.);
#ifdef MAP
  vUv = (uUvM * vec3(uv, 1.)).xy; vC = vec3(0.);
#ifdef WATER
  vC.r = 1. - color.r; // lamps under it
#endif
#else
  vec3 c = pow(max(color.rgb, 0.), vec3(uLiftC.x)) * uLiftC.y; float l = dot(c, vec3(.2126, .7152, .0722)); vC = c * min(1., (.56 + (l - .56) * .45) / max(l, .56)); vUv = vec2(0.);
#endif
  gl_Position = projectionMatrix * viewMatrix * w;
}`;
export const DRAW_FS = /* glsl */`
precision mediump float; varying vec3 vC; varying highp vec3 vW; varying highp vec2 vUv, vL; uniform sampler2D tMap; uniform highp float uAlpha; uniform float uHaze; uniform vec3 uTint, uAir, uAirSun, uSun; uniform highp vec2 uLiftC; // as in DRAW_VS: a Mali chip refuses a program whose two halves differ in precision
${LIGHT_AT}
void main(){
  vec3 all, sun; lightAt(vL, all, sun); all -= sun * (1. - shaded(vW));
#ifdef MAP
  vec3 c = pow(texture2D(tMap, vUv).rgb, vec3(uLiftC.x)) * uLiftC.y; float l = dot(c, vec3(.2126, .7152, .0722)); c *= min(1., (.56 + (l - .56) * .45) / max(l, .56));
#elif defined(TINT)
  vec3 c = uTint;
#else
  vec3 c = vC;
#endif
  c *= all;
  if (uHaze > .001) { highp vec3 d = vW - cameraPosition; highp float l = length(d); float s = max(dot(d / l, uSun), 0.); c = mix(c, mix(uAir, uAirSun, s * s), (1. - exp(-max(l - 2., 0.) * .017)) * uHaze); }
  gl_FragColor = vec4(c, 1.) * uAlpha;
}`;
export const FLOOR_FS = /* glsl */`
precision mediump float; varying highp vec3 vW; uniform sampler2D tGA, tGB; uniform float uLK; uniform vec4 uFloorAt2; uniform vec3 uShadowCol, uPoolCol, uFarCol, uSun; uniform vec4 uFloor;
void main(){
  highp vec2 u = (vW.xz - uFloorAt2.xy) / uFloorAt2.z + .5; vec2 f0 = vec2(1., 0.); if (u.x > 0. && u.y > 0. && u.x < 1. && u.y < 1.) { f0 = texture2D(tGA, u).rg; if (uLK > 0.) f0 = mix(f0, texture2D(tGB, u).rg, uLK); }
  highp float r = length(vW.xz * vec2(.86, 1.)) / uFloor.z; float lit = f0.x, occ = f0.y, f = max(0., 1. - r * r), pool = uFloor.y * f * f * f * mix(.22, 1., lit) * (1. - occ * .8);
  float s = clamp(1. - (1. - (1. - lit) * uFloor.x) * (1. - occ * uFloor.x * 1.1), 0., 1.), side = clamp(.5 + .8 * dot(vW.xz, normalize(uSun.xz)) / uFloor.z, 0., 1.); side *= side * (3. - 2. * side);
  vec4 o = vec4(mix(uFarCol, uPoolCol, side), 1.) * min(pool * mix(.75, 1.3, side), 1.); gl_FragColor = (vec4(uShadowCol, 1.) * s + o * (1. - s)) * uFloor.w;
}`;
// The last step of OUT_FS, at the end of every shader that draws straight to the page: soft shoulder, sRGB, dither.
// over: it lies over the map and lets some of it through. That was mixed in linear light, and here the page's own way mixes it, so the share changes to one that gives the same result on a floor of middling brightness.
export const finish = (fs, over = true) => fs.replace(/void main\(\)\s*\{/, 'void shade(){') + /* glsl */`
vec3 o_srgb(vec3 c){ return mix(c * 12.92, 1.055 * pow(max(c, vec3(1e-5)), vec3(1. / 2.4)) - .055, step(.0031308, c)); }
void main(){
  shade(); vec4 c = gl_FragColor; float a = clamp(c.a, 0., 1.);
  if (a <= .0005) { gl_FragColor = vec4(o_srgb(c.rgb + .03) - o_srgb(vec3(.03)), 0.); return; } // light that is only added: as it looks on a dark grey wall. Blended so that it adds less to what is bright already (the halos in model.js)
  vec3 k = max(c.rgb / a, 0.); k = mix(k, .72 + .28 * (1. - exp(-(k - .72) / .28)), step(.72, k));${over ? `
  if (a < .998) { float l = dot(k, vec3(.2126, .7152, .0722)); vec3 m = o_srgb(vec3(.06, l, mix(.06, l, a))); if (abs(m.y - m.x) > .04) a = clamp((m.z - m.x) / (m.y - m.x), 0., 1.); }` : ''}
  k = o_srgb(k); highp vec3 q = fract(vec3(gl_FragCoord.xyx) * .1031); q += dot(q, q.yzx + 33.33); gl_FragColor = vec4(min(k * a + (fract((q.x + q.y) * q.z) - .5) / 255., a), a);
}`;

export const DEPTH_VS = /* glsl */`
${GROW}
varying vec3 vW;
void main(){ vec4 w = modelMatrix * vec4(position, 1.); w.xyz = grown(w.xyz); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
export const DEPTH_FS = /* glsl */`
precision highp float; uniform float uAlpha; varying vec3 vW;
void main(){ if (uAlpha < .999 && fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715)))) >= uAlpha) discard; gl_FragColor = vec4(1.); }`;
export const HEIGHT_FS = /* glsl */`
precision highp float; varying vec3 vW; void main(){ gl_FragColor = vec4(vW.y, 1., 0., 1.); }`;

export const INST_DEPTH_VS = /* glsl */`
void main(){ gl_Position = projectionMatrix * viewMatrix * modelMatrix * instanceMatrix * vec4(position, 1.); }`;

export const GROUND_VS = /* glsl */`
varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
export const GROUND_FS = /* glsl */`
${COMMON}
varying vec3 vW;
uniform sampler2D tContact, tContact2; uniform float uLower;
uniform vec4 uContact; // centre x, z, size
uniform vec3 uShadowCol, uPoolCol, uFarCol; uniform vec4 uFloor; // shadow opacity, pool opacity, pool radius, overall
void main(){
  vec2 c = (vW.xz - uContact.xy) / uContact.z + .5;
  vec2 ct = (c.x > 0. && c.y > 0. && c.x < 1. && c.y < 1.) ? mix(texture2D(tContact, vec2(c.x, 1. - c.y)).rg, texture2D(tContact2, vec2(c.x, 1. - c.y)).rg, uLower) : vec2(0.);
  float edge = 1. - smoothstep(.75, 1., max(abs(c.x - .5), abs(c.y - .5)) * 2.);
  float lit = sunlight(0., vW, vec3(0., 1., 0.), 6., 3.2);
  float occ = 1. - (1. - ct.r * .6 * edge) * (1. - ct.g * .6 * edge);
  // a very soft pool of light on the studio floor that fades to nothing; the cast shadow cuts into it
  float r = length(vW.xz * vec2(.86, 1.)) / uFloor.z, f = max(0., 1. - r * r), pool = uFloor.y * f * f * f * mix(.22, 1., lit) * (1. - occ * .8);
  float s = 1. - (1. - (1. - lit) * uFloor.x) * (1. - occ * uFloor.x * 1.1);
  s = clamp(s, 0., 1.);
  // a low sun rakes across the floor: bright on its own side, the colour of the sky on the far side
  float side = clamp(.5 + .8 * dot(vW.xz, normalize(uSun.xz)) / uFloor.z, 0., 1.); side *= side * (3. - 2. * side);
  vec4 o = vec4(mix(uFarCol, uPoolCol, side), 1.) * min(pool * mix(.75, 1.3, side), 1.);
  o = vec4(uShadowCol, 1.) * s + o * (1. - s);
  gl_FragColor = o * uFloor.w;
}`;

export const FULL_VS = /* glsl */`varying vec2 vUv; void main(){ vUv = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }`;
export const COPY_FS = /* glsl */`precision highp float; varying vec2 vUv; uniform sampler2D tSrc; uniform float uW; void main(){ gl_FragColor = texture2D(tSrc, vUv) * uW; }`;
export const BLUR_FS = /* glsl */`
precision highp float; varying vec2 vUv; uniform sampler2D tSrc; uniform vec2 uDir; uniform float uFirst;
vec2 g(vec2 u){ vec4 c = texture2D(tSrc, u); return uFirst > .5 ? vec2(step(.5, c.g)) : c.rg; }
void main(){
  vec2 s = vec2(0.); float w = 0.;
  for (int i = -20; i <= 20; i++) { float x = float(i) / 9., u = float(i) / 21., k = exp(-.5 * x * x) * (1. - u * u) * (1. - u * u);
    s.r += k * g(vUv + uDir * float(i) * .09).r; s.g += k * g(vUv + uDir * float(i)).g; w += k; }
  gl_FragColor = vec4(s / w, 0., 1.);
}`;
// Final step: soft shoulder, sRGB, dither against banding.
export const OUT_FS = /* glsl */`
precision highp float; varying vec2 vUv; uniform sampler2D tSrc, tTop; uniform float uSeed, uK, uTop;
vec3 srgb(vec3 c){ return mix(c * 12.92, 1.055 * pow(max(c, vec3(1e-5)), vec3(1. / 2.4)) - .055, step(.0031308, c)); }
float h(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
void main(){
  vec4 c = texture2D(tSrc, vUv * uK); if (uTop > .5) { vec4 t = texture2D(tTop, vUv); c = t + c * (1. - clamp(t.a, 0., 1.)); } float a = clamp(c.a, 0., 1.); // tTop: what moves, over the picture of what does not
  if (a <= .0005) { gl_FragColor = vec4(0.); return; }
  vec3 k = max(c.rgb / a, 0.);
  k = mix(k, .72 + .28 * (1. - exp(-(k - .72) / .28)), step(.72, k));
  k = srgb(k);
  float d = (h(gl_FragCoord.xy) + h(gl_FragCoord.xy + 17.3) - 1.) / 255.;
  a = clamp(a + (a < .998 ? d : 0.), 0., 1.);
  gl_FragColor = vec4(min(k * a + d * step(.998, a), a), a);
}`;

// Tubes with a constant width on screen. Real geometry, so clipping and occlusion are exact in any view.
export const TUBE_VS = /* glsl */`
attribute vec3 aOff; attribute vec2 aT; // x: 0..1 flight time, y: length along the path
uniform float uR, uPx, uTaper, uMinR;
varying vec2 vT; varying vec3 vO, vV;
void main(){
  vec4 w = modelMatrix * vec4(position, 1.); vT = aT; vO = aOff; vV = cameraPosition - w.xyz;
  float d = max(-(viewMatrix * w).z, .02);
  float taper = mix(1., .62 + .38 * smoothstep(0., .55, aT.x), uTaper);
  w.xyz += aOff * max(uR * uPx * d * taper, uMinR);
  gl_Position = projectionMatrix * viewMatrix * w;
}`;
export const TUBE_FS = /* glsl */`
precision highp float; varying vec2 vT; varying vec3 vO, vV;
uniform vec3 uCol; uniform float uA, uHead, uAhead, uDash, uFrom, uSoft;
void main(){
  float a = uA * (vT.x <= uHead ? 1. : uAhead);
  if (uSoft > .5) { float k = abs(dot(normalize(vO), normalize(vV))); a *= smoothstep(0., .95, k); }
  if (vT.x < uFrom) a = 0.;
  if (uDash > 0.) { float f = abs(fract(vT.y / uDash) - .5) * 2., w = fwidth(vT.y / uDash) * 2.; a *= smoothstep(.42 - w, .42 + w, f); }
  if (a < .004) discard;
  gl_FragColor = vec4(uCol * a, a);
}`;

// Small marks with a constant size on screen: ring, dot, drop, star, burst.
export const MARK_VS = /* glsl */`
attribute vec3 iPos; attribute vec4 iCol; attribute vec3 iShape; // kind, radius px, turn
uniform float uPx; varying vec2 vP; varying vec4 vC; varying vec3 vS;
void main(){
  vec4 v = viewMatrix * vec4(iPos, 1.); float r = iShape.y + 3.;
  vP = position.xy * r; vC = iCol; vS = iShape;
  v.xy += position.xy * r * uPx * max(-v.z, .01);
  gl_Position = projectionMatrix * v; gl_Position.z -= .0005 * gl_Position.w;
}`;
export const MARK_FS = /* glsl */`
precision highp float; varying vec2 vP; varying vec4 vC; varying vec3 vS; uniform vec3 uInk, uFillC;
float star(vec2 p, float r, float n, float m){ float a = atan(p.y, p.x), s = 3.14159265 / n; a = mod(a + s, 2. * s) - s; p = length(p) * vec2(cos(a), abs(sin(a)));
  vec2 A = vec2(r, 0.), B = r * m * vec2(cos(s), sin(s)), e = B - A, q = p - A; return (e.y * q.x - e.x * q.y) / length(e); }
void main(){
  float R = vS.y, d; vec2 p = vP; int k = int(vS.x + .5);
  if (k == 0) { d = abs(length(p) - R + .9) - .9; float a = (1. - smoothstep(-.6, .6, d)) * vC.a, f = (1. - smoothstep(-.6, .6, length(p) - R + 1.)) * vC.a;
    vec4 o = vec4(uFillC, 1.) * f * .8; o = vec4(vC.rgb, 1.) * a + o * (1. - a); if (o.a < .004) discard; gl_FragColor = o; return; }
  if (k == 5) { float a = exp(-dot(p, p) / (R * R) * 2.6) * vC.a; if (a < .004) discard; gl_FragColor = vec4(vC.rgb * a, a); return; }
  if (k == 1) d = length(p) - R * .82;
  else if (k == 2) { vec2 q = p / R; q.y -= .02; float w = .74 * sqrt(max(0., 1. - q.y * q.y)) * (1. - smoothstep(-.35, 1.05, q.y) * .85); d = (abs(q.x) - w) * R * .8; d = max(d, abs(p.y) - R); }
  else if (k == 6) { float u = (p.x - p.y) * .7071, v = (p.x + p.y) * .7071; d = min(max(length(p) - R * 1.02, R * .3 - abs(u)), max(abs(u) - R * .13, abs(v) - R * 1.4)); } // a smoke struck through
  else if (k == 3) d = star(p, R * 1.18, 4., .5);
  else d = star(p, R * 1.1, 8., .72);
  float a = (1. - smoothstep(-.6, .6, d - 1.5)) * vC.a, f = 1. - smoothstep(-.6, .6, d);
  if (a < .004) discard;
  gl_FragColor = vec4(mix(uInk, vC.rgb, f) * a, a);
}`;

// Flat decal that follows the floor: the true footprint of an effect, or soft contact shade under it.
export const DECAL_VS = /* glsl */`
attribute vec3 aP; varying vec3 vP; varying vec3 vW;
void main(){ vP = aP; vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; vec4 v = viewMatrix * w; v.xyz *= 1. - .03 / max(length(v.xyz), .1); gl_Position = projectionMatrix * v; }`;
export const DECAL_FS = /* glsl */`
precision highp float; varying vec3 vP; varying vec3 vW; uniform vec3 uCol, uCol2; uniform float uA, uMode, uGrowR;
float n2(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f); vec4 h = fract(sin(vec4(dot(i, vec2(12.9, 78.2)), dot(i + vec2(1, 0), vec2(12.9, 78.2)), dot(i + vec2(0, 1), vec2(12.9, 78.2)), dot(i + vec2(1, 1), vec2(12.9, 78.2)))) * 43758.5); return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y); }
void main(){
  float r = length(vP.xy), w = fwidth(r), a; vec3 c = uCol;
  if (uMode < .5) { float e = 1. - smoothstep(uGrowR - w, uGrowR, r), ring = e * smoothstep(uGrowR - w * 3.4, uGrowR - w * 2.4, r); a = max(e * .3, ring); }
  else if (uMode < 1.5) { a = 1. - smoothstep(.45, 1., r); a *= a; }
  else { vec2 q = vP.xy * 5.; float f = r + (n2(q + 3.) * .6 + n2(q * 2.3) * .3 - .45) * .42; float g = uGrowR * .86;
    a = 1. - smoothstep(g - w * 1.5, g + w * 1.5, f); c = mix(uCol2, uCol, smoothstep(.1, .95, f / max(g, .01))); }
  a *= uA * vP.z; if (a < .004) discard; gl_FragColor = vec4(c * a, a);
}`;

// Fire: low tongues over the real floor, soft at the edge, lit from within but matte.
export const FIRE_FS = /* glsl */`
${COMMON}
varying vec3 vW; uniform vec3 uC, uCol, uCol2; uniform float uA, uK, uSize, uRad; uniform mat4 uVP; uniform sampler2D tHigh;
float flame(vec3 p, out float hh){
  vec2 q = p.xz - uC.xz; float r = length(q) / uRad; hh = 0.; if (r > 1.15) return -1.;
  float f = texelFetch(tHigh, ivec2((vec2(p.x, -p.z) / uSize + .5) * 2048.), 0).r; if (abs(f - uC.y) > .55) return -1.;
  float edge = r + (vnoise(vec3(q * 2.6, 3.)) - .5) * .5, body = 1. - smoothstep(uK * .55, uK * .98, edge); if (body <= 0.) return -1.;
  // narrow tongues that lean and thin out as they rise
  vec2 w = q + vec2(vnoise(vec3(q * 3., p.y * 2. - uTime * 2.6)) - .5, vnoise(vec3(q * 3. + 9., p.y * 2. - uTime * 2.6)) - .5) * (p.y - f) * .7;
  float t = vnoise(vec3(w * 7.5, 1. + uTime * 1.9)) * .6 + vnoise(vec3(w * 15., 4. + uTime * 3.4)) * .4; t = smoothstep(.28, .8, t);
  float H = .03 + body * (.05 + .80 * t * t) * (1.1 - .55 * r); hh = (p.y - f) / H; return 1. - hh;
}
void main(){
  vec3 ro = cameraPosition, rd = normalize(vW - ro); float top = uC.y + .85, bot = uC.y - .5, y = abs(rd.y) < 1e-3 ? -1e-3 : rd.y;
  float t0 = (top - ro.y) / y, t1 = (bot - ro.y) / y; if (t0 > t1) { float s = t0; t0 = t1; t1 = s; }
  vec3 oc = ro - uC; float a2 = dot(rd.xz, rd.xz), b = dot(oc.xz, rd.xz), c = dot(oc.xz, oc.xz) - uRad * uRad * 1.3, h = b * b - a2 * c; if (h < 0.) discard; h = sqrt(h);
  t0 = max(max(t0, (-b - h) / a2), .02); t1 = min(t1, (-b + h) / a2); if (t1 <= t0) discard;
  float dt = (t1 - t0) / 40., t = t0 + dt * ign(gl_FragCoord.xy), A = 0., z = -1.; vec3 C = vec3(0.);
  for (int i = 0; i < 40; i++) { vec3 p = ro + rd * t; float hh, d = flame(p, hh);
    if (d > 0.) { float al = 1. - exp(-smoothstep(0., .4, d) * dt * 13.); float y = (p.y - uC.y) / .5; vec3 col = mix(uCol * vec3(.34, .26, .24), uCol, smoothstep(.02, .30, y)); col = mix(col, uCol2, smoothstep(.34, 1., y) * .85); C += (1. - A) * al * col; A += (1. - A) * al; if (z < 0. && A > .25) z = t; if (A > .97) break; }
    t += dt; }
  A *= uA; if (A < .01) discard; if (z < 0.) z = t;
  vec4 cp = uVP * vec4(ro + rd * z, 1.); gl_FragDepth = clamp(cp.z / cp.w * .5 + .5, 0., 1.);
  gl_FragColor = vec4(C * uA, A);
}`;

export const SOLID_VS = /* glsl */`
#ifdef USE_INSTANCING
attribute vec3 iTone;
#endif
varying vec3 vN, vW, vT; varying float vY; uniform float uGrowR;
void main(){
  vec3 p = position; mat4 m = modelMatrix; vT = vec3(1.);
  #ifdef USE_INSTANCING
  m = m * instanceMatrix; vT = iTone;
  #endif
  vY = p.y; vec4 w = m * vec4(p, 1.); vW = w.xyz; vN = normalize(mat3(m) * (normal / vec3(dot(m[0].xyz, m[0].xyz), dot(m[1].xyz, m[1].xyz), dot(m[2].xyz, m[2].xyz))));
  gl_Position = projectionMatrix * viewMatrix * w;
}`;
export const SOLID_FS = /* glsl */`
${COMMON}
varying vec3 vN, vW, vT; varying float vY; uniform vec3 uCol, uCol2; uniform float uA, uFlame;
void main(){
  vec3 n = normalize(vN); vec3 c = mix(uCol, uCol2, smoothstep(.05, .95, vY) * uFlame) * mix(vec3(1.), vT, uFlame);
  float nl = max(dot(n, uSun), 0.) * .8 + .2 * (dot(n, uSun) * .5 + .5);
  vec3 lit = c * (uSunCol * nl + ambient(n));
  gl_FragColor = vec4(mix(lit, c, uFlame * .7), 1.) * uA;
}`;

// Smoke: a cotton-wool cloud. A smooth union of puffs, roughened with noise, ray-marched and lit like a solid matte body.
export const SMOKE_VS = /* glsl */`varying vec3 vW; void main(){ vec4 w = modelMatrix * vec4(position, 1.); vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;
export const SMOKE_FS = /* glsl */`
${COMMON}
varying vec3 vW; uniform vec4 uPuff[PUFFS]; uniform vec3 uC, uRoom; uniform float uA, uK, uFloor; uniform sampler2D tSky; uniform vec4 uSkyAt;
${INDIRECT}
uniform mat4 uVP;
float base(vec3 p){ float d = 1e3; for (int i = 0; i < PUFFS; i++) { vec4 b = uPuff[i]; if (b.w < .01) continue; float e = length(p - b.xyz) - b.w; float h = max(.24 - abs(d - e), 0.) / .24; d = min(d, e) - h * h * .06; } return d; }
float rough(vec3 p){ vec3 q = p * 3.1 + uC * 7. + vec3(.07, -.16, .05) * uTime; return (vnoise(q * .8) - .5) * .30 + (vnoise(q * 1.9 + 4.) - .5) * .11 + (vnoise(q * 4.3) - .5) * .022; }
float map(vec3 p){ float d = base(p); if (d < .35) d += rough(p) * uK; return d; }
void main(){
  vec3 ro = cameraPosition, rd = normalize(vW - ro), oc = ro - uC; float b = dot(oc, rd), c = dot(oc, oc) - 2.1 * 2.1, h = b * b - c;
  if (h < 0.) discard; h = sqrt(h); float t = max(-b - h, .02), T = -b + h, best = 1e3, bt = t; float d = 1e3; bool hit = false;
  t += ign(gl_FragCoord.xy) * .04;
  float fuzz = .10;
  for (int i = 0; i < 44; i++) { vec3 p = ro + rd * t; d = map(p); if (d < best) { best = d; bt = t; } if (d < .006) { hit = true; break; } t += max(d * .72, .012); if (t > T) break; }
  float a = hit ? 1. : 1. - smoothstep(0., fuzz, best); a *= a; a *= uA; if (a < .01) discard;
  vec3 p = ro + rd * (hit ? t : bt);
  vec2 e = vec2(.05, -.05);
  vec3 n = normalize(e.xyy * map(p + e.xyy) + e.yyx * map(p + e.yyx) + e.yxy * map(p + e.yxy) + e.xxx * map(p + e.xxx));
  float ao = 0.; for (int i = 1; i <= 4; i++) { float s = float(i) * .11; ao += (s - map(p + n * s)) * exp2(-float(i)) * 2.4; } ao = clamp(1. - ao * 1.15, .25, 1.);
  float th = 0.; for (int i = 1; i <= 4; i++) { float s = float(i) * .13; th += max(0., s - map(p + uSun * s)); } float soft = exp(-th * 1.7);
  float nl = dot(n, uSun), dif = smoothstep(-.6, 1., nl) * soft;
  float low = smoothstep(-.1, .9, p.y - uFloor);
  // in the shade of a tall building or under a roof, a cloud is lit by what reaches it there
  float sun = cleared(p, uC), sky = texture2D(tSky, (p.xz - uSkyAt.xy) / uSkyAt.z).r, open = sky < .9 ? smoothstep(.02, .42, sky * 1.275) : 1.; soft *= sun;
  vec3 soak = mix(uRoom * (1.15 + .45 * n.y), ambient(n) + uSkyCol * .18, open);
#ifdef BOUNCE
  if (sky < .9) soak = indirect(p, n) * (1.2 + .3 * n.y);
#endif
  vec3 L = uSunCol * dif * sun * .95 + soak * mix(.62, 1.12, low) * mix(ao, 1., .3);
  // thin edges let the sun through, strongest when you look toward it
  float edge = 1. - max(dot(n, -rd), 0.); L += uSunCol * edge * edge * edge * smoothstep(-.35, .7, nl) * soft * (.3 + .7 * max(dot(rd, uSun), 0.));
  vec4 cp = uVP * vec4(p, 1.); float z = cp.z / cp.w * .5 + .5; gl_FragDepth = clamp(z, 0., 1.);
  gl_FragColor = vec4(air(vec3(.97, .975, .985) * L, p, ro), 1.) * a;
}`;

export const SKY_FS = /* glsl */`
precision highp float; varying vec2 vUv; uniform vec3 uTop, uAir, uAirSun, uSun; uniform float uA, uDisc; uniform mat4 uInv; uniform vec3 uEye;
void main(){
  vec4 p = uInv * vec4(vUv * 2. - 1., 1., 1.); vec3 d = normalize(p.xyz / p.w - uEye); float y = max(d.y, 0.);
  // the horizon is brightest under the sun, and the glow climbs higher there
  float to = .5 + .5 * dot(normalize(d.xz + 1e-5), normalize(uSun.xz)), s = max(dot(d, uSun), 0.);
  vec3 c = mix(uTop, mix(uAir, uAirSun, to * to * to), exp(-y * mix(4.2, 2., to * to)));
  c = mix(c, uAirSun, uDisc * (.45 * pow(s, 14.) + .4 * pow(s, 160.))); c += uAirSun * uDisc * smoothstep(.9990, .9996, s);
  gl_FragColor = vec4(c, 1.) * uA;
}`;
