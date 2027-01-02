// The same map several times side by side, each with its own light: one model, one camera, one canvas. For lighting.html.
// A pane is a place on the canvas with its own sun, shadow map and resting picture. One whose light changes is drawn anew in every frame,
// while the others keep the smooth picture they have, so an animation in one costs the others nothing.
import { HalfFloatType, LinearFilter, WebGLRenderTarget } from 'three';
import { FRAMES, between, halton } from './studio.js';
import * as X from './shaders.js';

export class Panes {
  constructor(st, els) { this.st = st; this.scale = 1; this.slow = this.quick = 0; const o = between(st.look, st.look, 1); this.list = els.map(el => ({ el, x: 0, y: 0, w: 0, h: 0, zoom: 1, o, n: 0, fresh: true, sig: '' })); this.shadows(); }
  shadows() { const st = this.st; for (const p of this.list) { st.sh = p.sh || null; st.makeShadow(); p.sh = st.sh; p.sig = ''; } }
  // Where the panes are on the page, in CSS pixels from the corner of the canvas. True when one has moved or changed size.
  measure(canvas) {
    const c = canvas.getBoundingClientRect(); let moved = false;
    for (const p of this.list) { const r = p.el.getBoundingClientRect(), b = { x: r.left - c.left, y: r.top - c.top, w: r.width, h: r.height }; if (Object.keys(b).some(k => Math.abs(b[k] - p[k]) > .2)) { Object.assign(p, b); moved = true; } } return moved;
  }
  size(d) {
    for (const p of this.list) { const w = Math.max(2, Math.round(p.w * d)), h = Math.max(2, Math.round(p.h * d)); if (p.rt && p.rt.width === w && p.rt.height === h) continue; p.rt?.dispose(); p.acc?.dispose(); p.n = 0;
      const o = { type: HalfFloatType, minFilter: LinearFilter, magFilter: LinearFilter, generateMipmaps: false }; p.rt = new WebGLRenderTarget(w, h, { ...o, samples: 4 }); p.acc = new WebGLRenderTarget(w, h, { ...o, depthBuffer: false }); }
  }
  // Panes can differ in shape, so each has its own zoom beside that of the camera: what it takes to show the whole map when the first one does. fit() gives the visible height that takes.
  measureZoom(rig, fit) { const { W, H } = rig, first = this.list[0]; for (const p of this.list) { if (p.w < 2) continue; rig.W = p.w; rig.H = p.h; p.fits = fit().h; p.zoom = p.fits / first.fits; } rig.W = W; rig.H = H; }
  // A pixel of one pane in pixels of the first, which is what the camera counts in: s for distances, x and y for places.
  toFirst(el, rig) { const p = this.list.find(q => q.el === el), s = p.zoom * rig.H / p.h, a = rig.free(), { W, H } = rig; rig.W = p.w; rig.H = p.h; const b = rig.free(); rig.W = W; rig.H = H; return { s, x: x => a.cx + (x - b.cx) * s, y: y => a.cy + (y - b.cy) * s }; }
  // The light of one pane: a look, or a moment between two of them.
  light(i, a, b = a, k = 1) { const p = this.list[i]; p.o = between(a, b, k); p.fresh = true; }
  frame(rig, still) {
    const st = this.st, R = st.R, all = st.shadowDirty, { W, H, cur } = rig; let least = FRAMES;
    for (const p of this.list) {
      if (!p.rt || p.w < 2) continue; const live = !still || p.fresh; if (live || all) p.n = 0; p.fresh = false;
      if (live || p.n < FRAMES) {
        const { n } = p.o; st.sh = p.sh; st.light.tShadow.value = p.sh.depthTexture; st.az = n.az; st.el = n.el; st.apply(p.o); st.setSun(st.climb); const sig = [n.az, n.el, st.climb].join(); if (all || sig !== p.sig) { p.sig = sig; st.shadow(); }
        if (!live) p.n++; const i = live ? 0 : p.n, k = live ? this.scale : 1, w = Math.round(p.rt.width * k), h = Math.round(p.rt.height * k);
        st.light.uFrame.value = i; rig.W = p.w; rig.H = p.h; rig.cur = { ...cur, h: cur.h * p.zoom }; rig.jx = i ? (halton(i, 2) - .5) / st.dpr : 0; rig.jy = i ? (halton(i, 3) - .5) / st.dpr : 0; rig.update(); st.u.px.value = rig.px; st.u.view.value.set(w, h);
        p.rt.viewport.set(0, 0, w, h); p.rt.scissor.set(0, 0, w, h); st.draw(p.rt, rig.cam); if (i) st.pass(X.COPY_FS, { tSrc: p.rt.texture, uW: 1 }, p.acc, 1 / i); p.k = k;
      }
      least = Math.min(least, p.n); R.setViewport(Math.round(p.x * st.dpr), st.h - Math.round(p.y * st.dpr) - p.rt.height, p.rt.width, p.rt.height); st.out((p.n ? p.acc : p.rt).texture, null, p.n ? 1 : p.k);
    }
    rig.W = W; rig.H = H; rig.cur = cur; rig.jx = rig.jy = 0; rig.update(); st.shadowDirty = false; st.n = least;
  }
  // A slow machine draws what changes at a lower resolution, and gets the sharper picture back when it keeps up. At rest the panes refine their picture, which may take as long as it takes.
  pace(dt) {
    if (dt > 200 || this.st.n > 0) { this.slow = this.quick = 0; return; } if (dt > 27) { this.slow++; this.quick = 0; } else { this.slow = Math.max(0, this.slow - 1); this.quick = dt < 20 ? this.quick + 1 : 0; }
    if (this.slow > 10 && this.scale > .4) { this.scale = Math.max(.4, this.scale - .15); this.slow = 0; this.wait = Math.min((this.wait || 120) * 2, 4000); } else if (this.quick > (this.wait || 120) && this.scale < 1) { this.scale = Math.min(1, this.scale + .15); this.quick = 0; }
  }
  dispose() { for (const p of this.list) { p.sh.depthTexture.dispose(); p.sh.dispose(); p.rt?.dispose(); p.acc?.dispose(); } }
}
