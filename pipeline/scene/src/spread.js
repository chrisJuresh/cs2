// A light that runs over the floor from one or more places, as a page around this one asks for it: the floor as corners and triangles in game units, and when the light reaches each corner.
import { BufferAttribute, BufferGeometry, Color, DoubleSide, Mesh, ShaderMaterial } from 'three';
import { MOVES } from './model.js';
import { PM } from './throws.js';

const VS = /* glsl */`
attribute vec3 aT; varying vec3 vT; uniform float uLift;
void main(){ vT = aT; vec4 w = modelMatrix * vec4(position, 1.); w.y = max(w.y, 0.) + uLift * aT.z; gl_Position = projectionMatrix * viewMatrix * w; }`;
// bright where it has only just arrived, calmer behind, and quieter overall once it has been out for long
const FS = /* glsl */`
precision highp float; varying vec3 vT; uniform float uNow, uHigh; uniform vec3 uTint;
void main(){ float e = uNow - vT.x; if (e <= 0.) discard; float a = min(1., e / .12) * (.42 + .45 * exp(-e / .45)) * clamp(1.9 - (uNow - vT.y) / 16., .4, 1.) * mix(1., uHigh, vT.z); gl_FragColor = vec4(uTint * a, a); }`;
const NEAR = .5, OVER = .04; // the floor it gets is put on the one that is drawn when that is this close, and a little over it: on stairs and slopes they are not the same

export class Spread {
  constructor(env) {
    this.at = 0; this.map = null; this.mat = new ShaderMaterial({ vertexShader: VS, fragmentShader: env.finish ? env.finish(FS) : FS, ...PM, depthWrite: false, side: DoubleSide, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -8, uniforms: { uNow: { value: 0 }, uHigh: { value: 1 }, uLift: { value: 0 }, uTint: { value: new Color(1, .07, .045) } } });
    const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(new Float32Array(9), 3)); g.setAttribute('aT', new BufferAttribute(new Float32Array(9), 3));
    this.mesh = new Mesh(g, this.mat); this.mesh.name = 'spread'; this.mesh.frustumCulled = false; this.mesh.renderOrder = 6; this.mesh.layers.set(MOVES); this.mesh.visible = false;
  }
  get on() { return this.mesh.visible; }
  // M: the map on show.
  // d: {map, at, corners, triangles, when, born}, when and born in seconds after `at` (as of Date.now()); null: dark
  set(d, M) {
    this.mesh.visible = !!d; if (!d) return; const n = d.when.length, g = new BufferGeometry(), t = new Float32Array(n * 3), p = new Float32Array(n * 3), v = this.mesh.position.clone(), up = M.hasLower && M.levels.upper;
    for (let i = 0; i < n; i++) { M.toWorld(d.corners[i * 3], d.corners[i * 3 + 1], d.corners[i * 3 + 2], v); const f = M.floorAt(v.x, v.z, v.y); p[i * 3] = v.x; p[i * 3 + 1] = (f != null && Math.abs(f - v.y) < NEAR ? Math.max(f, v.y - .1) : v.y) + OVER; p[i * 3 + 2] = v.z; t[i * 3] = Math.min(d.when[i], 1e5); t[i * 3 + 1] = d.born[i]; t[i * 3 + 2] = up && M.levelAt(v.x, v.z, v.y).tHigh === up.tHigh ? 1 : 0; }
    g.setAttribute('position', new BufferAttribute(p, 3)); g.setAttribute('aT', new BufferAttribute(t, 3)); g.setIndex(new BufferAttribute(d.triangles, 1)); this.mesh.geometry.dispose(); this.mesh.geometry = g; this.at = d.at; this.up = up; this.tick();
  }
  tick() { const u = this.mat.uniforms; u.uNow.value = (Date.now() - this.at) / 1000; u.uLift.value = this.up ? this.up.uLift.value : 0; u.uHigh.value = this.up ? this.up.show ?? 1 : 1; }
  dispose() { this.mesh.geometry.dispose(); this.mat.dispose(); }
}
