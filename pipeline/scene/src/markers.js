// DOM markers: real buttons placed over the canvas, with calm overlap avoidance.
import { Vector3 } from 'three';

const CSS = '.mk{will-change:transform;z-index:1}.mk.mini{z-index:0;min-height:0;width:12px;height:12px;padding:0;border-radius:50%;gap:0}.mk.mini>*{display:none}.mk.mini::after{content:"";position:absolute;inset:-8px}' +
  '.mk>.mk-type{display:none}.mk.mini>.mk-type{display:block}' +
  '.mk-position.has-yaw::before{content:"";position:absolute;z-index:-1;left:50%;top:50%;width:0;height:0;margin:-6px 0 0 0;border:6px solid transparent;border-right:0;border-left:9px solid var(--wedge,#14110f);transform-origin:0 50%;transform:rotate(var(--yaw)) translateX(15px)}.mk-position.ring.has-yaw::before{transform:rotate(var(--yaw)) translateX(19px)}.mk-joins{position:absolute;inset:0;z-index:-1;pointer-events:none}.mk-join{position:absolute;left:0;top:0;visibility:hidden}.mk-position.mini::before{display:none}';

export class Markers {
  constructor(root, emit) {
    this.root = root; this.emit = emit; this.items = new Map(); this.order = []; this.sig = ''; this.show = 1;
    root.style.pointerEvents = 'none'; root.style.isolation = 'isolate';
    this.joins = []; this.lines = document.createElement('div'); this.lines.className = 'mk-joins'; root.append(this.lines); // lines between markers, under them all
    // defaults come first in the head, so the page's own stylesheet always wins
    this.style = document.createElement('style'); this.style.textContent = CSS; document.head.prepend(this.style);
    this.dead = false; document.fonts && document.fonts.ready.then(() => { if (!this.dead) { this.measure(); this.onfonts && this.onfonts(); } });
  }
  set(list, toWorld) {
    const sig = JSON.stringify(list.map(m => [m.key, m.kind, m.x, m.y, m.z, m.label, m.n, !!m.active, !!m.dim, !!m.minor, m.yaw ?? null, m.type ?? null, m.badge ?? null, !!m.ring, m.joins ?? null]));
    if (sig === this.sig) return false; this.sig = sig;
    const seen = new Set(); this.order = list.map(m => {
      const id = m.kind + ' ' + m.key; seen.add(id); let it = this.items.get(id);
      if (!it) {
        const el = document.createElement('button'); el.type = 'button'; el.dataset.key = m.key; el.style.position = 'absolute'; el.style.left = el.style.top = '0'; el.style.pointerEvents = 'auto'; el.style.touchAction = 'none'; el.style.visibility = 'hidden';
        it = { el, kind: m.kind, key: m.key, mini: false, w: 0, h: 0, world: new Vector3(), scr: new Vector3(), vis: null, since: -1e9 };
        el.addEventListener('click', e => { e.stopPropagation(); this.emit('pick', { kind: it.kind, key: it.key }); });
        const on = () => this.emit('hover', { kind: it.kind, key: it.key }), off = () => this.emit('hover', null);
        el.addEventListener('pointerenter', on); el.addEventListener('pointerleave', off); el.addEventListener('focus', on); el.addEventListener('blur', off);
        this.items.set(id, it);
      }
      const html = JSON.stringify([m.label, m.n, m.type, m.badge]);
      if (it.html !== html) {
        it.html = html; it.el.textContent = '';
        const add = (c, t) => { const s = document.createElement('span'); s.className = c; s.textContent = t; it.el.append(s); };
        if (m.kind === 'position') { add('mk-n', m.n ?? ''); if (m.badge) add(`mk-badge ${m.badge === 'solo' ? 'solo' : ''}`, m.badge); } else { add('mk-label', m.label ?? ''); if (m.n != null) add('mk-n', m.n); if (m.type) add(`mk-type ic ${m.type}`, ''); } // the icon shows only while the label is shrunk to a dot
        it.el.title = m.kind === 'position' ? m.label ?? '' : ''; it.el.setAttribute('aria-label', m.kind === 'position' ? `${m.n}. ${m.label ?? ''}${m.badge ? `, ${m.badge}` : ''}` : m.n != null ? `${m.label}, ${m.n}` : m.label ?? ''); it.w = 0;
      }
      it.active = !!m.active; it.type = m.type; it.yaw = m.yaw; it.dim = !!m.dim; it.minor = !!m.minor; it.ring = !!m.ring; toWorld(m.x, m.y, m.z, it.world);
      it.el.setAttribute('aria-pressed', it.active); this.cls(it); return it;
    });
    this.lines.textContent = ''; this.joins = list.flatMap((m, i) => (m.joins || []).map(k => ({ a: this.order[i], b: this.order.find(o => o.kind === m.kind && o.key === k) }))).filter(j => j.b);
    for (const j of this.joins) { j.el = document.createElement('div'); j.el.className = `mk-join${j.a.dim || j.b.dim ? ' dim' : ''}`; this.lines.append(j.el); }
    for (const [id, it] of this.items) if (!seen.has(id)) { it.el.remove(); this.items.delete(id); }
    // keep the DOM in list order, so tabbing follows it; only touch it when needed
    const held = this.root.contains(document.activeElement) ? document.activeElement : null; // moving an element drops its focus
    this.order.forEach((it, i) => { if (this.root.children[i] !== it.el) this.root.insertBefore(it.el, this.root.children[i] || null); });
    if (held && document.activeElement !== held && held.isConnected) held.focus({ preventScroll: true });
    this.measure(); return true;
  }
  cls(it) { const c = `mk mk-${it.kind}${it.mini ? ' mini' : ''}${it.type ? ' typed' : ''}${it.dim ? ' dim' : ''}${it.active ? ' active' : ''}${it.yaw != null ? ' has-yaw' : ''}${it.ring ? ' ring' : ''}`; if (it.c !== c) it.el.className = it.c = c; }
  measure() {
    const m = this.order.filter(it => it.mini); for (const it of m) it.el.classList.remove('mini');
    for (const it of this.order) { it.w = it.el.offsetWidth; it.h = it.el.offsetHeight; }
    for (const it of m) it.el.classList.add('mini');
  }
  // Places labels in list order (active ones first). A label only changes size after a clear margin and a short dwell, so nothing flickers.
  update(rig, lift, now, screenYaw, instant) {
    const W = rig.W, H = rig.H, P = rig.pads, done = [], edge = p => Math.max(p - 20, 4), held = (v, lo, hi) => Math.max(lo, Math.min(v, hi)); let again = false;
    const op = this.show < .999 ? this.show.toFixed(2) : ''; if (this.op !== op) this.root.style.opacity = this.op = op; // on the layer, so a faded marker keeps its own
    const run = it => {
      const s = rig.project(it.kind === 'place' ? this.tmp(it.world, lift) : it.world, it.scr), d = it.mini && it.kind === 'place' ? rig.project(it.world, this._d || (this._d = new Vector3())) : s; // a dot sits on the floor, a label above it
      const vis = this.show > .02 && s.z > 0 && s.x > P.left - 4 && s.x < W - P.right + 4 && s.y > P.top - 6 && s.y < H - P.bottom + 6;
      if (vis !== it.vis) { it.vis = vis; it.gone = false; this.changed = true; it.el.style.visibility = vis ? 'visible' : 'hidden'; }
      if (!vis) return;
      // a label whose place is near an edge is held inside it, so that none of its words are cut off
      const up = it.kind === 'place' ? 1 : .5, x = held(s.x, edge(P.left) + it.w / 2, W - edge(P.right) - it.w / 2), y = Math.max(s.y, edge(P.top) + it.h * up);
      const full = m => ({ x0: x - it.w / 2 - m, x1: x + it.w / 2 + m, y0: y - it.h * up - m, y1: y + it.h * (1 - up) + m });
      const b = full(it.kind === 'place' ? (it.mini ? 11 : 5) : it.mini ? 5 : -1); let hit = !!it.minor; // a minor place is a dot from the start
      if (it.active) hit = false; else if (!hit) for (const o of done) if (b.x0 < o.x1 && b.x1 > o.x0 && b.y0 < o.y1 && b.y1 > o.y0) { hit = true; break; }
      if (hit !== it.mini) { if (instant || now - it.since > 260 || it.fresh !== false) { it.mini = hit; this.changed = again = true; it.since = now; this.cls(it); } else again = true; }
      it.fresh = false;
      // dots that would sit on a label or on another dot wait until you zoom in; every place is in the list as well
      if (it.mini && it.kind === 'place' && !it.active && it.el !== document.activeElement) {
        const g = (it.gone ? 10 : 6) + (it.type ? 1 : 0), gone = done.some(o => d.x - g < o.x1 && d.x + g > o.x0 && d.y - g < o.y1 && d.y + g > o.y0);
        if (gone !== !!it.gone) { it.gone = gone; it.el.style.visibility = gone ? 'hidden' : 'visible'; } if (gone) return;
      } else if (it.gone) { it.gone = false; it.el.style.visibility = 'visible'; }
      const r = it.type ? 8 : 7; done.push(it.box = it.mini ? { x0: d.x - r, x1: d.x + r, y0: d.y - r, y1: d.y + r } : full(1));
      const t = `translate(${(it.mini ? d.x : x).toFixed(1)}px,${(it.mini ? d.y : y).toFixed(1)}px) translate(-50%,${it.mini || up === .5 ? '-50%' : '-100%'})`;
      if (it.t !== t) it.el.style.transform = it.t = t; it.px = it.mini ? d.x : x; it.py = it.mini ? d.y : y; // where it is drawn, for the lines
      if (it.yaw != null) { const y = screenYaw(it).toFixed(1) + 'deg'; if (it.yy !== y) it.el.style.setProperty('--yaw', it.yy = y); }
    };
    for (const it of this.order) if (it.active) run(it);
    for (const it of this.order) if (!it.active) run(it);
    for (const j of this.joins) {
      const a = j.a, b = j.b, x = b.px - a.px, y = b.py - a.py, css = j.a.vis && j.b.vis ? `visibility:visible;width:${Math.hypot(x, y).toFixed(1)}px;transform:translate(${a.px.toFixed(1)}px,${a.py.toFixed(1)}px) rotate(${Math.atan2(y, x).toFixed(4)}rad)` : '';
      if (j.css !== css) j.el.style.cssText = j.css = css;
    }
    return again;
  }
  // The marker closest to a fingertip that missed them all: dots are smaller than a finger.
  near(p, r) {
    let best = null; if (this.show < .5) return best;
    for (const it of this.order) {
      if (!it.vis || it.gone || !it.box) continue; const b = it.box, d = Math.hypot(Math.max(b.x0 - p.x, 0, p.x - b.x1), Math.max(b.y0 - p.y, 0, p.y - b.y1));
      if (d <= r && (!best || d < best.d)) best = { kind: it.kind, key: it.key, d };
    }
    return best;
  }
  tmp(w, lift) { return (this._v || (this._v = new Vector3())).set(w.x, w.y + lift, w.z); }
  dispose() { this.dead = true; for (const it of this.items.values()) it.el.remove(); this.items.clear(); this.order = []; this.joins = []; this.lines.remove(); this.style.remove(); }
}
