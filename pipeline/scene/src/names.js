// The callouts written on the map. Plain words, not buttons: they lie under the markers, step aside for them, and the largest areas come first, so zooming in brings out more.
import { Vector3 } from 'three';

const CSS = '.nm{position:absolute;inset:0;z-index:-1;pointer-events:none;contain:strict}.nm span{position:absolute;left:0;top:0;white-space:nowrap;opacity:0;transition:opacity .25s}.nm .on{opacity:1}';

export class Names {
  constructor(root) {
    this.box = document.createElement('div'); this.box.className = 'nm'; this.box.setAttribute('aria-hidden', 'true'); root.append(this.box); this.list = []; this.sig = '[]'; this.v = new Vector3();
    this.style = document.createElement('style'); this.style.textContent = CSS; document.head.prepend(this.style); // first in the head, so the page's own stylesheet wins
  }
  set(list, toWorld) {
    const sig = JSON.stringify(list); if (sig === this.sig) return false; this.sig = sig; this.box.textContent = '';
    this.list = list.map(n => { const el = document.createElement('span'); el.textContent = n.name; this.box.append(el); return { el, world: toWorld(n.x, n.y, n.z), on: false, at: 0 }; });
    this.measure(); return true;
  }
  measure() { for (const n of this.list) { n.w = n.el.offsetWidth; n.h = n.el.offsetHeight; } }
  // taken: the boxes of the markers on show
  update(rig, taken) {
    const P = rig.pads, done = [...taken];
    for (const n of this.list) {
      const s = rig.project(n.world, this.v), x = s.x, y = s.y, w = n.w / 2, h = n.h / 2; let to = null;
      if (s.z > 0 && x - w > P.left - 12 && x + w < rig.W - P.right + 12 && y - h > P.top - 12 && y + h < rig.H - P.bottom + 12)
        for (const k of [n.at, 0, 1, -1]) { // in the middle, or just below or above what stands there; it stays where it is while it can
          const u = y + k * (n.h + 3), m = n.on ? 1 : 5; if (!done.some(o => x - w - m < o.x1 && x + w + m > o.x0 && u - h - m / 2 < o.y1 && u + h + m / 2 > o.y0)) { to = { k, u }; break; }
        }
      if (!!to !== n.on) n.el.className = (n.on = !!to) ? 'on' : ''; if (!to) continue;
      n.at = to.k; done.push({ x0: x - w, x1: x + w, y0: to.u - h, y1: to.u + h }); const t = `translate(${(x - w).toFixed(1)}px,${(to.u - h).toFixed(1)}px)`; if (n.t !== t) n.el.style.transform = n.t = t;
    }
  }
  dispose() { this.box.remove(); this.style.remove(); this.list = []; }
}
