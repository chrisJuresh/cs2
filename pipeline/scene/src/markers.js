// DOM markers: real buttons placed over the canvas, with calm overlap avoidance.
import { Vector3 } from 'three';

// Each button sits in a bare holder that carries its place on the screen. Working out the style of a button takes the browser about twenty times as long as that of a plain box, and every one of them moves in every frame.
// The holder also says what lies on top, as the button's own z-index only counts inside it.
// A rifle in the colours of its ring: slices of a pie around the middle of the circle, seen only inside the rifle. The rifle is drawn lying down and turned 45 degrees back by style.css, so the slices turn 45 on.
const slices = (svg, key) => { const body = svg.querySelector('path'); body.insertAdjacentHTML('afterend', `<clipPath id="awp-${key}"><path d="${body.getAttribute('d')}"/></clipPath><g clip-path="url(#awp-${key})"><g class="cut"></g></g>`); return svg.querySelector('.cut'); };
const cut = (g, arcs, turn) => { const p = a => { const r = (a + turn - 45) * Math.PI / 180; return `${(200 * Math.cos(r)).toFixed(1)} ${(200 * Math.sin(r)).toFixed(1)}`; }; g.innerHTML = arcs.map(([c, a, b]) => `<path style="fill:var(--p${c})" d="M0 0L${[0, .25, .5, .75, 1].map(f => p(a + (b - a) * f)).join('L')}Z"/>`).join(''); };
// A rifle that shows whose it is lies on that player's part of the ring: along it, barrel up, never upside down. When two share the AWP, it lies across the place where their colours meet and is split there, each with their share of its length.
const LONG = { true: [18, 12.16], false: [13, 10.47] }, near = a => ((a % 360) + 540) % 360 - 180, deg = Math.PI / 180; // its length, and how far its middle is from the middle of the circle: --w and --o * 1.414 in style.css, with room and on a phone
const lay = (it, room, instant) => { // -> whether it is still sliding
  const [w, d] = LONG[room], [[a, s], b] = it.whose, arrow = it.yy == null ? null : parseFloat(it.yy) + 90, was = it.lie, half = Math.atan(w / 2 / d) / deg + 3, arcs = it.ring, last = was?.goal ?? 135; let best = null;
  // which way the barrel points along the ring: up, so against the clock on the right half. It only turns over once it is well past the top or the bottom
  const way = t => { const x = near(t); return was && (Math.abs(x) < 12 || Math.abs(x) > 168) ? was.way : x > 0 ? -1 : 1; };
  const offer = (t, over) => { const cost = Math.abs(near(t - 135)) + (arrow == null ? 0 : Math.max(0, 62 - Math.abs(near(t - arrow))) * 4) + Math.abs(near(t - last)) * .3; if (!best || cost < best.cost) best = { at: t, cost, ...over }; };
  const on = c => arcs.findIndex(x => x[0] === c), i = on(a), j = b ? on(b[0]) : -1, n = arcs.length;
  if (j >= 0) for (const [p, q, t] of [[i, j, arcs[i][2]], [j, i, arcs[j][2]]]) if ((p + 1) % n === q) for (const g of [-1, 1]) { // where p ends and q begins. g: which way the barrel would point
    const front = (g > 0) === (q === i) ? a : b[0], f = front === a ? 1 - s : s, at = t - g * Math.atan((f - .5) * w / d) / deg; if (way(at) === g) offer(at, { way: g, f, back: front === a ? b[0] : a, front });
  }
  if (!best) { const [, from, to] = arcs[i], mid = (from + to) / 2, play = to - from > 359 ? 180 : Math.max(0, (to - from) / 2 - half); for (let t = mid - play; t <= mid + play + .01; t += Math.max(1, play / 45)) offer(t, null); best.way = way(best.at); best.f = 1; best.back = best.front = a; }
  const goal = best.at, far = was ? near(goal - was.at) : 0, slide = !instant && best.f === 1 && (was?.slide || Math.abs(far) > 20) && Math.abs(far) > 1; if (slide) { best.at = was.at + Math.max(-8, Math.min(8, far * .2)); best.way = way(best.at); } // a rifle of one colour slides when it makes way for the arrow
  const x = near(best.at), low = was && Math.abs(Math.abs(x) - 90) < 8 ? was.low : Math.abs(x) > 90, r = (best.at - 90) * deg, key = [best.at.toFixed(1), best.way, low, room].join(); it.lie = { at: best.at, goal, slide, way: best.way, low }; if (it.laid === key) return slide; it.laid = key;
  const e = it.cut.ownerSVGElement.style; e.left = `calc(50% + var(--o) * ${(Math.SQRT2 * Math.cos(r)).toFixed(3)})`; e.top = `calc(50% + var(--o) * ${(Math.SQRT2 * Math.sin(r)).toFixed(3)})`; e.transform = `translate(-50%, -50%) rotate(${(best.way < 0 ? best.at - 180 : best.at).toFixed(1)}deg) scale(1, ${(best.way < 0) === low ? 1 : -1})`;
  const fill = [best.back, best.front, best.f].join(); if (it.fill === fill) return slide; it.fill = fill; it.cut.style.transform = 'none'; const X = (88 * best.f).toFixed(1);
  it.cut.innerHTML = `<path style="fill:var(--p${best.back})" d="M-9-9H${best.f < 1 ? X : 99}V40H-9Z"/>${best.f < 1 ? `<path style="fill:var(--p${best.front})" d="M${X}-9H99V40H${X}Z"/>` : ''}`; return slide;
};
const CSS = '.mk-at{position:absolute;left:0;top:0;will-change:transform;z-index:1}.mk-at.z0{z-index:0}.mk-at.z2{z-index:2}.mk-at.z3{z-index:3}.mk-at.z5{z-index:5}.mk-at:is(:hover,:has(>:focus-visible)){z-index:6}.mk-at>.mk{position:relative}.mk{z-index:1}.mk.mini{z-index:0;min-height:0;width:12px;height:12px;padding:0;border-radius:50%;gap:0}.mk.mini>:not(.mk-paint){display:none}.mk.mini::after{content:"";position:absolute;inset:-8px}' +
  '.mk>.mk-set{display:none}.mk.mini.kinds{width:auto;height:auto;background:none;box-shadow:none}.mk.mini>.mk-set{display:grid}.mk-measure .mk-set{transform:none!important;transition:none!important}' +
  '.mk-turn{position:absolute;z-index:-1;left:50%;top:50%;width:0;height:0}.mk-turn::before{content:"";position:absolute;left:0;top:0;width:0;height:0;margin:-6px 0 0 0;border:6px solid transparent;border-right:0;border-left:9px solid var(--wedge,#14110f);transform:translateX(15px)}.mk-position.ring .mk-turn::before{transform:translateX(19px)}.mk-gun{position:absolute;inset:-20px;pointer-events:none}.mk-gun>svg{position:absolute;overflow:visible}.mk-joins{position:absolute;inset:0;z-index:-1;pointer-events:none;contain:strict}.mk-join,.mk-leash{position:absolute;left:0;top:0;visibility:hidden}.mk-leash{height:1.5px;margin-top:-.75px;transform-origin:0 50%;background:var(--wedge,#14110f)}.mk-leash::after{content:"";position:absolute;right:-2.5px;top:-1.75px;width:5px;height:5px;border-radius:50%;background:inherit}';

// What a small place shows: a tiny shape for each type of grenade, the same as where it lands (MARK_FS), with a count when there is more than one lineup.
// The shapes of one place touch, so their edges run together and it reads as one thing. The group is centred on its exact spot.
const ease = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); }, outline = a => 'M' + a.map(v => v.map(n => n.toFixed(2)).join(' ')).join('L') + 'Z';
const star = (r, n, inner) => outline(Array.from({ length: n * 2 }, (_, i) => { const q = i * Math.PI / n, k = i % 2 ? r * inner : r; return [k * Math.cos(q), k * Math.sin(q)]; }));
const half = Array.from({ length: 31 }, (_, i) => { const y = -1 + i / 15, q = y - .02; return [.74 * Math.sqrt(Math.max(0, 1 - q * q)) * (1 - ease(-.35, 1.05, q) * .85), -y]; }); // one side of the drop
const slant = a => outline(a.map(([u, v]) => [(u + v) * .7071, (u - v) * .7071])), side = Array.from({ length: 13 }, (_, i) => { const q = 1.272 * (i / 6 - 1); return [1.02 * Math.cos(q), 1.02 * Math.sin(q)]; }); // a smoke struck through: half a disc, and the stroke between the halves
const SHAPES = { block: slant(side) + slant(side.map(([u, v]) => [-u, v])) + slant([[-.13, -1.4], [.13, -1.4], [.13, 1.4], [-.13, 1.4]]), smoke: star(.88, 16, 1), molotov: outline([...half, ...half.slice().reverse().map(([x, y]) => [-x, y])]), flash: star(1.18, 4, .5), he: star(1.08, 8, .72) };
function badge(kinds) {
  const pairs = kinds.length > 3 ? [0, 2] : kinds.length > 1 ? [0] : [], most = Math.max(0, ...pairs.map(i => kinds[i][1])), t = document.createElement('template'); // the counts that stand between two shapes need room there
  t.innerHTML = `<span class="mk-set mk-${kinds.length}${most > 9 ? ' mk-wide' : most > 1 ? ' mk-counted' : ''}">${kinds.map(([k, n]) => `<span class="mk-one mk-${k}"><svg viewBox="-1.5 -1.5 3 3" aria-hidden="true"><path d="${SHAPES[k]}"/></svg>${n > 1 ? `<b>${n}</b>` : ''}</span>`).join('')}</span>`;
  return t.content.firstChild;
}

const ORDERS = {}, orders = n => ORDERS[n] ||= (function all(left) { return left.length < 2 ? [left] : left.flatMap(i => all(left.filter(j => j !== i)).map(r => [i, ...r])); })([...Array(n).keys()].slice(1)).map(r => [0, ...r]); // every way around the circle
const DOT = [{ x0: -6, x1: 6, y0: -6, y1: 6 }];
const ROOM = '(min-width:600px) and (min-height:500px)', GAP = 10, FAR = 34; // computers and tablets have room to move positions apart: px between two circles, and the furthest one moves

export class Markers {
  constructor(root, emit) {
    this.root = root; this.emit = emit; this.room = matchMedia(ROOM); this.items = new Map(); this.sizes = new Map(); this.order = []; this.sig = ''; this.show = 1;
    root.style.pointerEvents = 'none'; root.style.isolation = 'isolate';
    this.joins = []; this.lines = document.createElement('div'); this.lines.className = 'mk-joins'; root.append(this.lines); // lines between markers, under them all
    // defaults come first in the head, so the page's own stylesheet always wins
    this.style = document.createElement('style'); this.style.textContent = CSS; document.head.prepend(this.style);
    this.dead = false; document.fonts && document.fonts.ready.then(() => { if (!this.dead) this.anew(); });
    this.anew = () => { this.measure(true); this.onfonts && this.onfonts(); }; this.looks = ['(max-width:899px)', '(max-width:599px), (max-height:499px)', '(pointer:coarse)'].map(q => matchMedia(q)); for (const q of this.looks) q.addEventListener('change', this.anew); // style.css gives markers other sizes there
  }
  set(list, toWorld) {
    const sig = JSON.stringify(list.map(m => [m.key, m.kind, m.x, m.y, m.z, m.label, m.n, !!m.active, !!m.look, !!m.dim, !!m.minor, m.yaw ?? null, m.kinds ?? null, m.badge ?? null, !!m.ring, !!m.soft, !!m.faint, m.gun ?? null, m.paint ?? null, m.joins ?? null, m.ties ?? null]));
    if (sig === this.sig) return false; this.sig = sig;
    const seen = new Set(); this.order = list.map(m => {
      const id = m.kind + ' ' + m.key; seen.add(id); let it = this.items.get(id);
      if (!it) {
        const el = document.createElement('button'); el.type = 'button'; el.dataset.key = m.key; const at = document.createElement('div'); at.append(el); el.style.pointerEvents = 'auto'; el.style.touchAction = 'none'; el.style.visibility = 'visible'; at.style.transform = 'translate(-999px,-999px)'; // out of sight until it is placed
        it = { el, at, kind: m.kind, key: m.key, mini: false, w: 0, h: 0, world: new Vector3(), scr: new Vector3(), vis: null, since: -1e9 };
        el.addEventListener('click', e => { // the room to press around small shapes overlaps its neighbours', so take the one closest to the finger
          e.stopPropagation(); if (e.detail && this.show <= .02) return; /* a finger can't mean what isn't there to see yet; a key can, as it is already named */ const o = this.root.getBoundingClientRect(), to = e.detail && it.mini && this.closest({ x: e.clientX - o.left, y: e.clientY - o.top }, 40) || it; this.emit('pick', { kind: to.kind, key: to.key });
        });
        const on = () => this.emit('hover', { kind: it.kind, key: it.key }), off = () => this.emit('hover', null);
        el.addEventListener('pointerenter', on); el.addEventListener('pointerleave', off); el.addEventListener('focus', on); el.addEventListener('blur', off);
        this.items.set(id, it);
      }
      const html = JSON.stringify([m.label, m.n, m.kinds, m.badge, m.paint, m.yaw != null, m.gun, m.whose]);
      if (it.html !== html) {
        it.html = html; it.el.textContent = '';
        const add = (c, t) => { const s = document.createElement('span'); s.className = c; s.textContent = t; it.el.append(s); };
        if (m.kind === 'position') { if (m.paint) { add('mk-paint', ''); it.arcs = null; if (m.paint.length < 2) it.el.lastChild.style.background = `var(--p${m.paint[0][0]})`; } add('mk-n', m.n ?? ''); if (m.badge) add(`mk-badge ${m.badge === 'solo' ? 'solo' : ''}`, m.badge); it.yy = null; if (m.yaw != null) { add('mk-turn', ''); it.turn = it.el.lastChild; } it.cut = null; if (m.gun) { add('mk-gun', ''); it.el.lastChild.innerHTML = m.gun; if (m.paint) { it.cut = slices(it.el.lastChild.firstChild, m.key); it.whose = m.whose; it.ring = m.paint.length < 2 ? [[m.paint[0][0], 0, 360]] : null; it.laid = it.fill = it.lie = null; if (it.ring && !it.whose) cut(it.cut, it.ring, 0); } } } else { add('mk-label', m.label ?? ''); if (m.n != null) add('mk-n', m.n); if (m.kinds) it.el.append(badge(m.kinds)); }
        it.el.title = m.kind === 'position' ? `${m.label ?? ''}${m.gun ? ', often held with an AWP' : ''}` : ''; it.el.setAttribute('aria-label', m.kind === 'position' ? `${m.n}. ${m.label ?? ''}${m.badge ? `, ${m.badge}` : ''}${m.gun ? ', often held with an AWP' : ''}` : m.n != null ? `${m.label}, ${m.n}` : m.label ?? ''); it.w = 0;
      }
      it.active = !!m.active; it.look = it.active || !!m.look; it.kinds = m.kinds; it.yaw = m.yaw; it.dim = !!m.dim; it.minor = !!m.minor; it.faint = !!m.faint; it.ring = !!m.ring; it.soft = !!m.soft; it.paint = m.paint; toWorld(m.x, m.y, m.z, it.world);
      it.el.setAttribute('aria-pressed', it.active); this.cls(it); return it;
    });
    this.lines.textContent = ''; this.joins = ['ties', 'joins'].flatMap(how => list.flatMap((m, i) => (m[how] || []).map(k => ({ soft: how === 'ties', a: this.order[i], b: this.order.find(o => o.kind === m.kind && o.key === k) })))).filter(j => j.b); // the faint ones first, so they lie under the others
    for (const j of this.joins) { j.el = document.createElement('div'); j.el.className = `mk-join${j.soft ? ' soft' : ''}${j.a.dim || j.b.dim ? ' dim' : ''}`; this.lines.append(j.el); }
    for (const it of this.order) if (it.kind === 'position') { it.leash = { el: document.createElement('div') }; it.leash.el.className = 'mk-leash'; this.lines.append(it.leash.el); } // from a moved position back to its exact spot
    for (const [id, it] of this.items) if (!seen.has(id)) { it.at.remove(); this.items.delete(id); }
    // keep the DOM in list order, so tabbing follows it; only touch it when needed
    const held = this.root.contains(document.activeElement) ? document.activeElement : null; // moving an element drops its focus
    this.order.forEach((it, i) => { if (this.root.children[i] !== it.at) this.root.insertBefore(it.at, this.root.children[i] || null); });
    if (held && document.activeElement !== held && held.isConnected) held.focus({ preventScroll: true });
    this.measure(); return true;
  }
  // On a tablet or phone a mask over the whole layer costs as much as drawing the map, so there each marker fades by itself. --edge0 and --edge1 (top, right, bottom) say where it is gone and where it is whole.
  rim() { const css = getComputedStyle(this.root), len = n => css.getPropertyValue(n).trim().split(/\s+/).map(parseFloat), a = len('--edge0'), b = len('--edge1'); this.edges = a.length === 3 && b.length === 3 && !(a.concat(b).some(isNaN)) ? [a, b] : null; }
  fade(it, x, y, W, H) {
    const d = [y, W - x, H - y], a = this.edges ? d.reduce((a, v, i) => a * Math.min(1, Math.max(0, (v - this.edges[0][i]) / (this.edges[1][i] - this.edges[0][i]))), 1) : 1, o = a > .995 ? '' : a.toFixed(2);
    if (it.o !== o) it.at.style.opacity = it.o = o;
  }
  cls(it) { const c = `mk mk-${it.kind}${it.mini ? ' mini' : ''}${it.kinds ? ' kinds' : ''}${it.dim ? ' dim' : ''}${it.active ? ' active' : ''}${it.yaw != null ? ' has-yaw' : ''}${it.ring ? ' ring' : ''}${it.soft ? ' soft' : ''}${it.faint ? ' faint' : ''}${it.paint ? ' painted' : ''}`; if (it.c === c) return; it.el.className = it.c = c;
    it.at.className = `mk-at z${it.active ? 5 : /^(me|seen|lost|old)$/.test(it.kind) ? 3 : !it.mini ? 1 : it.kind === 'position' ? 2 : 0}`; }
  // Measuring makes the browser lay out the page on the spot, so only what was never measured before is: the same words and shapes keep their size.
  measure(all) {
    if (all) this.sizes.clear(); if (all || this.edges === undefined) this.rim();
    const fresh = this.order.filter(it => { const s = !all && this.sizes.get(it.kind + it.html); if (s) Object.assign(it, s); return !s; }); if (!fresh.length) return;
    this.root.classList.add('mk-measure');
    for (const it of fresh) it.el.classList.remove('mini');
    for (const it of fresh) { it.w = it.el.offsetWidth; it.h = it.el.offsetHeight; }
    for (const it of fresh) if (it.kinds) it.el.classList.add('mini');
    for (const it of fresh) if (it.kinds) { // where its shapes and counts are, seen from the exact spot
      const c = it.el.getBoundingClientRect(), x = (c.left + c.right) / 2, y = (c.top + c.bottom) / 2;
      it.parts = [...it.el.querySelectorAll('path, b')].map(e => { const q = e.getBoundingClientRect(); return { x0: q.left - x, x1: q.right - x, y0: q.top - y, y1: q.bottom - y }; });
    }
    for (const it of fresh) { it.el.classList.toggle('mini', it.mini); if (it.w) this.sizes.set(it.kind + it.html, { w: it.w, h: it.h, parts: it.parts }); }
    this.root.classList.remove('mk-measure');
  }
  // Places labels in list order (the open one and the one being looked at first). A label only changes size after a clear margin and a short dwell, so nothing flickers.
  update(rig, lift, now, screenYaw, instant) {
    const hits = b => done.some(o => b.x0 < o.x1 && b.x1 > o.x0 && b.y0 < o.y1 && b.y1 > o.y0), at = (it, x, y, m) => (it.parts || DOT).map(q => ({ x0: x + q.x0 - m, x1: x + q.x1 + m, y0: y + q.y0 - m, y1: y + q.y1 + m }));
    const W = rig.W, H = rig.H, P = rig.pads, done = [], edge = p => Math.max(p - 20, 4), held = (v, lo, hi) => Math.max(lo, Math.min(v, hi)); let again = false;
    const op = this.show < .999 ? this.show.toFixed(2) : ''; if (this.op !== op) this.root.style.opacity = this.op = op; // on the layer, so a faded marker keeps its own
    // a label whose place is near an edge is held inside it, so that none of its words are cut off
    const base = (it, s) => it.kind === 'position' ? [s.x, s.y] : [held(s.x, edge(P.left) + it.w / 2, W - edge(P.right) - it.w / 2), Math.max(s.y, edge(P.top) + it.h)];
    // coming: about to fade in with the map. They are laid out now, while nobody is turning it yet: showing them all later costs a tablet a tenth of a second.
    // positions and small points slide under the buttons and off the edge of the map, where the page fades them out; names stay clear of both
    const seen = (it, s) => (this.show > .02 || this.coming) && s.z > 0 && (it.kind === 'position' || it.kind === 'hold' && !it.look ? s.x > -40 && s.x < W + 40 && s.y > -40 && s.y < H + 40 : s.x > P.left - 4 && s.x < W - P.right + 4 && s.y > P.top - 6 && s.y < H - P.bottom + 6);
    if (this.spread(it => { const s = rig.project(it.world, it.scr); return seen(it, s) && base(it, s); }, now, instant)) again = true;
    const run = it => {
      const tag = it.kind !== 'position', s = rig.project(tag ? this.tmp(it.world, lift) : it.world, it.scr), d = it.mini && tag ? rig.project(it.world, this._d || (this._d = new Vector3())) : s; // a dot sits on the floor, a label above it
      const vis = seen(it, s);
      if (vis !== it.vis) { it.vis = vis; it.gone = false; this.changed = true; it.el.style.visibility = vis ? 'visible' : 'hidden'; }
      if (!vis) { it.px = s.x; it.py = s.y; return; } // its lines still lead there
      const up = tag ? 1 : .5, b0 = base(it, s), x = b0[0] + (it.ox || 0), y = b0[1] + (it.oy || 0), round = it.kind === 'position';
      const full = m => ({ x0: x - it.w / 2 - m, x1: x + it.w / 2 + m, y0: y - it.h * up - m, y1: y + it.h * (1 - up) + m });
      const m = round ? (it.mini ? 6 : 1) : it.mini ? 11 : 5, b = full(m); let hit = !!it.minor; // a minor place is a dot from the start
      if (it.look) hit = false; else if (!hit) for (const o of done) if (round && o.r ? Math.hypot(x - o.x, y - o.y) < o.r + it.w / 2 + m : b.x0 < o.x1 && b.x1 > o.x0 && b.y0 < o.y1 && b.y1 > o.y0) { hit = true; break; }
      if (hit !== it.mini) { if (instant || now - it.since > 260 || it.fresh !== false) { it.mini = hit; this.changed = again = true; it.since = now; this.cls(it); } else again = true; }
      it.fresh = false;
      // place dots that would sit on a label or on another dot wait until you zoom in; every place is in the list as well. Held spots stay, partly under a position if they have to
      if (it.mini && it.kind === 'place' && !it.look && it.el !== document.activeElement) {
        const gone = at(it, d.x, d.y, it.gone ? 2.5 : 1).some(hits);
        if (gone !== !!it.gone) { it.gone = gone; it.el.style.visibility = gone ? 'hidden' : 'visible'; } if (gone) return;
      } else if (it.gone) { it.gone = false; it.el.style.visibility = 'visible'; }
      it.boxes = it.mini ? at(it, d.x, d.y, 1) : [full(1)]; if (round) Object.assign(it.boxes[0], it.mini ? { x: d.x, y: d.y, r: 0 } : { x, y, r: it.w / 2 }); if (it.kind === 'place' || !it.mini) done.push(...it.boxes); // a small position is see-through, so nothing makes room for it
      const t = `translate(${(it.mini ? d.x : x).toFixed(1)}px,${(it.mini ? d.y : y).toFixed(1)}px) translate(-50%,${it.mini || up === .5 ? '-50%' : '-100%'})`;
      if (it.t !== t) it.at.style.transform = it.t = t; it.px = it.mini ? d.x : x; it.py = it.mini ? d.y : y; this.fade(it, it.px, it.py, W, H); // where it is drawn, for the lines
      if (it.yaw != null) { const y = screenYaw(it).toFixed(1) + 'deg'; if (it.yy !== y) { it.yy = y; if (round) it.turn.style.transform = `rotate(${y})`; else it.el.style.setProperty('--yaw', y); } } // a custom property is slower: everything inside the button could depend on it
    };
    for (const it of this.order) if (it.look) run(it);
    for (const it of this.order) if (!it.look) run(it);
    for (const j of this.joins) {
      const a = j.a, b = j.b, x = b.px - a.px, y = b.py - a.py; this.line(j, a.scr.z > 0 && b.scr.z > 0, a, x, y, Math.hypot(x, y));
    }
    for (const it of this.order) if (it.leash) {
      const x = it.scr.x - it.px, y = it.scr.y - it.py, d = Math.hypot(x, y); this.line(it.leash, it.vis && !it.mini && d > it.w / 2 + 6, it, x, y, d);
    }
    this.face(); for (const it of this.order) if (it.cut && it.whose && it.ring && !it.mini && lay(it, this.room.matches, instant)) again = true;
    return again;
  }
  // from a marker, x and y further on. Each part is set by itself and only when it changed, which is much quicker than a whole style text
  line(o, on, from, x, y, d) {
    if (o.on !== on) o.el.style.visibility = (o.on = on) ? 'visible' : 'hidden'; if (!on) return;
    const w = d.toFixed(1) + 'px', t = `translate(${from.px.toFixed(1)}px,${from.py.toFixed(1)}px) rotate(${Math.atan2(y, x).toFixed(4)}rad)`; if (o.w !== w) o.el.style.width = o.w = w; if (o.t !== t) o.el.style.transform = o.t = t;
  }
  // Where there is room, positions that would overlap move apart, no further than they need to. Worked out afresh from the exact spots each time, so the same view always looks the same.
  spread(where, now, instant) {
    const k = 1 - Math.exp(-Math.min(now - (this.last ?? now), 100) / 80), all = []; this.last = now; let moving = false;
    for (const it of this.order) if (it.kind === 'position') { const p = this.room.matches && where(it); if (p) all.push({ it, x: p[0], y: p[1], x0: p[0], y0: p[1] }); else it.ox = it.oy = undefined; }
    for (let turn = 0, hit = true; hit && turn < 40; turn++) {
      hit = false;
      for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) {
        const a = all[i], b = all[j], need = (a.it.w + b.it.w) / 2 + GAP; let x = b.x - a.x, y = b.y - a.y, d = Math.hypot(x, y); if (d >= need - .5) continue;
        hit = true; if (d < .01) { x = Math.cos(i + j); y = Math.sin(i + j); d = 1; } const by = (need - Math.hypot(b.x - a.x, b.y - a.y)) / 2 / d; a.x -= x * by; a.y -= y * by; b.x += x * by; b.y += y * by;
      }
      for (const q of all) { const x = q.x - q.x0, y = q.y - q.y0, d = Math.hypot(x, y); if (d > FAR) { q.x = q.x0 + x / d * FAR; q.y = q.y0 + y / d * FAR; } }
    }
    for (const { it, x, y, x0, y0 } of all) { // glide there, so that turning the map never makes one jump
      const u = x - x0, v = y - y0; if (instant || it.ox == null || Math.hypot(u - it.ox, v - it.oy) < .3) { it.ox = u; it.oy = v; } else { it.ox += (u - it.ox) * k; it.oy += (v - it.oy) * k; moving = true; }
    }
    return moving;
  }
  // A spot shared by players has an arc for each. Every arc turns to the other spots in its colour, the near ones most, so the eye can follow a colour across the map.
  // The rifle on a spot takes the colours it lies on, and changes colour where the ring does.
  face() {
    const all = this.order.filter(it => it.paint && it.px != null);
    for (const it of all) {
      const A = it.paint; if (A.length < 2) continue;
      const to = A.map(([c]) => { let x = 0, y = 0; for (const o of all) { const s = o !== it && o.paint.find(q => q[0] === c)?.[1]; if (!s) continue; const u = o.px - it.px, v = o.py - it.py, d = Math.hypot(u, v) || 1, w = s / (d + 60) / d; x += u * w; y += v * w; } const n = Math.hypot(x, y); return n ? [x / n, y / n] : [0, 0]; });
      let best = null; for (const seq of orders(A.length)) { // the order around the circle and the turn that bring the arcs closest to where they should face
        let at = 0, x = 0, y = 0; for (const i of seq) { const o = (at + A[i][1] / 2) * 2 * Math.PI, c = Math.cos(o), s = Math.sin(o), [u, v] = to[i]; x += -v * c + u * s; y += u * c + v * s; at += A[i][1]; } // with 0 up and turning clockwise, a direction (u, v) is (-v, u)
        const fit = Math.hypot(x, y) + (it.seq === seq ? .08 : 0); if (!best || fit > best.fit) best = { fit, seq, turn: fit > .1 ? Math.atan2(y, x) * 180 / Math.PI : 0 };
      }
      const turn = best.turn.toFixed(1); if (it.arcs === turn && it.seq === best.seq) continue; it.arcs = turn; it.seq = best.seq;
      let at = 0; const g = 5; it.el.querySelector('.mk-paint').style.background = `conic-gradient(from ${turn}deg, ${best.seq.map(i => { const a = at * 360, b = (at += A[i][1]) * 360; return `transparent ${a.toFixed(1)}deg ${(a + g).toFixed(1)}deg, var(--p${A[i][0]}) ${(a + g).toFixed(1)}deg ${(b - g).toFixed(1)}deg, transparent ${(b - g).toFixed(1)}deg ${b.toFixed(1)}deg`; }).join(', ')})`;
      if (it.cut) { at = 0; it.ring = best.seq.map(i => [A[i][0], +turn + at * 360, +turn + (at += A[i][1]) * 360]); if (!it.whose) cut(it.cut, it.ring, 0); }
    }
  }
  // The marker closest to a fingertip that missed them all: dots are smaller than a finger.
  closest(p, r) {
    let best = null, mid = 0; if (this.show < .5) return best;
    for (const it of this.order) {
      if (!it.vis || it.gone || !it.boxes) continue;
      for (const b of it.boxes) { const d = Math.hypot(Math.max(b.x0 - p.x, 0, p.x - b.x1), Math.max(b.y0 - p.y, 0, p.y - b.y1)); const c = Math.hypot((b.x0 + b.x1) / 2 - p.x, (b.y0 + b.y1) / 2 - p.y); if (d <= r && (!best || d < best.d || d === best.d && c < mid)) { best = { kind: it.kind, key: it.key, d }; mid = c; } } // on both, the one it is more in the middle of
    }
    return best;
  }
  tmp(w, lift) { return (this._v || (this._v = new Vector3())).set(w.x, w.y + lift, w.z); }
  dispose() { this.dead = true; for (const q of this.looks) q.removeEventListener('change', this.anew); for (const it of this.items.values()) it.at.remove(); this.items.clear(); this.order = []; this.joins = []; this.lines.remove(); this.style.remove(); }
}
