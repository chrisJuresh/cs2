'use strict';
// A page to try out where the sun stands over each map. Directions here are those of a compass: 0 north, 90 east, 180 south. The scene counts from south (looks.js), so az() turns one into the other.
const $ = s => document.querySelector(s), root = document.documentElement, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), turn = d => ((d % 360) + 360) % 360, az = d => 180 - d, RAD = Math.PI / 180;
// sun: where the sun stands in the game itself, [direction, height], from light_environment in the map files. Train has one that is switched off.
const MAPS = {
  mirage:{name:'Mirage', sun:[312, 60]}, dust2:{name:'Dust II', sun:[227, 50]}, inferno:{name:'Inferno', sun:[52, 63]}, nuke:{name:'Nuke', sun:[244, 60]}, ancient:{name:'Ancient', sun:[227, 50]},
  anubis:{name:'Anubis', sun:[195, 61]}, cache:{name:'Cache', sun:[154, 45]}, overpass:{name:'Overpass', sun:[200, 52]}, train:{name:'Train', sun:[54, 15], off:true}, vertigo:{name:'Vertigo', sun:[216, 62]},
};
const SIDES = {t:'T', ct:'CT'}, LOW = 10, HIGH = 80, FLOORS = ['nuke', 'train', 'vertigo'], LENGTHS = [1.4, 3, 6, 12], other = s => s === 't' ? 'ct' : 't';
const WORDS = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'], word = d => WORDS[Math.round(turn(d) / 22.5) % 16];

/* ---- what you have chosen, kept in this browser ---- */
// for each map: t and ct [direction, height]; link 'across' (the other side of the compass), 'mirror' (east and west swapped, like morning and evening) or '' (each on its own); way 'south' or 'north', or '' for the shorter one, and south where morning and evening mirror each other, as on a real day
const opposite = (d, how) => how === 'mirror' ? turn(360 - d) : turn(d + 180);
function fromGame(m, height = 36) { const [d] = MAPS[m].sun, east = d < 180; return {t:[east ? turn(d + 180) : d, height], ct:[east ? d : turn(d + 180), height], link:'across', way:''}; } // the sun of the game keeps its half of the day: in the east it is the morning, CT
const site = () => ({t:[turn(180 - THEMES.t.dark.sun[0]), THEMES.t.dark.sun[1]], ct:[turn(180 - THEMES.ct.dark.sun[0]), THEMES.ct.dark.sun[1]], link:'mirror', way:''});
const good = v => v && ['t', 'ct'].every(s => Array.isArray(v[s]) && v[s].length === 2 && v[s].every(Number.isFinite)) && ['across', 'mirror', ''].includes(v.link);
let kept = {}; try { kept = JSON.parse(localStorage.getItem('lighting')) || {}; } catch {}
const all = Object.fromEntries(Object.keys(MAPS).map(m => [m, good(kept.maps?.[m]) ? kept.maps[m] : fromGame(m)]));
const ui = {map:'mirage', cam:'3d', level:'upper', length:LENGTHS.includes(kept.length) ? kept.length : 3, back:kept.back !== false, mode:root.dataset.theme};
const save = () => { try { localStorage.setItem('lighting', JSON.stringify({maps:all, length:ui.length, back:ui.back})); } catch {} };
const now = () => all[ui.map], LOOK = s => THEMES[s][ui.mode], lit = (s, a = az(now()[s][0])) => ({...LOOK(s), sun:[a, now()[s][1]]});

/* ---- the sun between the two sides ---- */
// From T to CT the scene turns from one number to the other, so the second is written the long way round where the sun has to go over the north
function path() {
  const a = az(now().t[0]), d = turn(az(now().ct[0]) - a), over = x => { const n = turn(-a) === 0 ? 0 : turn(-a); return x > 0 ? n <= x : n - 360 >= x; }; // over the south is past 0
  const [p, q] = [d, d - 360], south = over(p) && !over(q) ? p : over(q) && !over(p) ? q : Math.abs(p) <= Math.abs(q) ? p : q, short = now().link === 'mirror' || Math.abs(Math.abs(p) - 180) < .5 ? south : Math.abs(p) < Math.abs(q) ? p : q;
  const go = now().way === 'south' ? south : now().way === 'north' ? (south === p ? q : p) : short; return {from:a, to:a + go, way:go === south ? 'south' : 'north'};
}
const ease = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2; // as on the site
const go = {u:0, dir:1, rest:600, on:!matchMedia('(prefers-reduced-motion: reduce)').matches, last:0, touched:performance.now()};

/* ---- the page ---- */
const sides = Object.fromEntries(['t', 'ct', 'go'].map(s => { const e = $(`.side[data-side=${s}]`); return [s, {e, map:e.querySelector('.map'), face:e.querySelector('.face'), sky:e.querySelector('.sky'), sun:e.querySelector('.sun')}]; }));
const seg = (k, o, cur, name) => `<div class="seg" role="group" aria-label="${name}">${(Array.isArray(o) ? o : Object.entries(o)).map(([v, n]) => `<button data-${k}="${v}" aria-pressed="${v === String(cur)}">${n}</button>`).join('')}</div>`;
const press = (k, cur) => document.querySelectorAll(`[data-${k}]`).forEach(b => b.setAttribute('aria-pressed', b.dataset[k] === String(cur)));
function build() {
  $('#maps').innerHTML = Object.entries(MAPS).map(([m, o]) => `<button data-map="${m}"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="7"/><circle class="t" r="2.6"/><circle class="ct" r="2.6"/></svg>${o.name}</button>`).join('');
  for (const s in SIDES) $('#set-' + s).innerHTML = [['dir', 'Direction', 0, 359], ['up', 'Height', LOW, HIGH]].map(([k, n, a, b]) => `<div class="field"><span class="of">${n}</span><input type="range" min="${a}" max="${b}" data-of="${s}" data-what="${k}" aria-label="${n} of the sun on the ${SIDES[s]} side"><input type="number" inputmode="numeric" min="${a}" max="${b}" data-of="${s}" data-what="${k}" aria-label="${n} in degrees, ${SIDES[s]} side"><span class="word" data-word="${s}-${k}"></span></div>`).join('');
  $('#set-go').innerHTML = `<div class="play"><button class="plain" data-play></button><input type="range" id="at" min="0" max="1000" aria-label="How far from T to CT"></div>
    <div class="row">${seg('length', LENGTHS.map(l => [String(l), `${l} s`]), ui.length, 'How long it takes')}${seg('back', {true:'There and back', false:'T to CT only'}, ui.back, 'What repeats')}</div>
    <div class="row"><span>Sun passes</span>${seg('way', {south:'South', north:'North'}, '', 'Which way the sun goes')}</div>`;
  $('#both').innerHTML = `<button class="switch" role="switch" data-link><i></i>Keep the sides opposite</button>${seg('how', {across:'Straight across', mirror:'East and west swapped'}, '', 'What opposite means')}<span class="hint">Drag a sun, or a map to turn it.</span>
    <div class="end"><button class="plain" data-set="game"></button><button class="plain" data-set="site">As on the site now</button><button class="plain" data-copy>Copy all maps</button></div>`;
  $('[data-length="1.4"]').title = 'As fast as on the site';
}
function colours() {
  for (const s in SIDES) for (const [k, v] of Object.entries({bg:LOOK(s).ground, fg:LOOK(s).line, sun:{t:{dark:'#ffb04a', light:'#e88a1a'}, ct:{dark:'#ffe2c4', light:'#f0875c'}}[s][ui.mode]})) root.style.setProperty(`--${s}-${k}`, v);
}
function draw() {
  const n = now(), m = MAPS[ui.map]; press('map', ui.map); press('how', n.link); press('way', path().way); press('length', ui.length); press('back', ui.back);
  for (const s in SIDES) for (const [k, v] of [['dir', n[s][0]], ['up', n[s][1]]]) { for (const i of document.querySelectorAll(`[data-of=${s}][data-what=${k}]`)) if (i !== document.activeElement || i.type === 'range') i.value = Math.round(v); $(`[data-word=${s}-${k}]`).textContent = k === 'dir' ? word(v) : '°'; }
  for (const s in SIDES) document.querySelector(`[data-of=${s}][data-what=dir]`).setAttribute('aria-valuetext', `${Math.round(n[s][0])} degrees, ${word(n[s][0])}`);
  $('[data-link]').setAttribute('aria-checked', !!n.link); $('[aria-label="What opposite means"]').hidden = !n.link;
  for (const b of document.querySelectorAll('[data-map]')) for (const s in SIDES) { const a = all[b.dataset.map][s][0] * RAD, c = b.querySelector('.' + s); c.setAttribute('cx', 8 + 7 * Math.sin(a)); c.setAttribute('cy', 8 - 7 * Math.cos(a)); }
  const g = $('[data-set=game]'); g.textContent = `Direction from the game, ${word(m.sun[0])}`; g.title = m.off ? 'The game has this sun switched off on Train' : `In the game the sun on ${m.name} is ${m.sun[1]}° high. Your height stays as it is.`;
  $('#view').innerHTML = (FLOORS.includes(ui.map) ? seg('level', {upper:'Upper', lower:'Lower'}, ui.level, 'Floor') : '') + seg('cam', {'3d':'3D', top:'Top down'}, ui.cam, 'Camera') + `<button class="plain" data-reset>Reset view</button>` + seg('mode', {dark:'Dark', light:'Light'}, ui.mode, 'Page');
}
const playing = () => { $('[data-play]').textContent = go.on ? 'Pause' : 'Play'; };

/* ---- the sun over each map: on the ring it stands on the horizon, in the middle right overhead ---- */
const view = {az:11, el:47};
function ring(p) { const W = p.map.clientWidth, H = p.map.clientHeight, flat = Math.max(.3, Math.sin(view.el * RAD)), r = Math.min(W / 2 - 24, (H / 2 - 24) / flat); return {cx:W / 2, cy:H / 2 + 6, rx:r, ry:r * flat}; }
function place(s, a, el) { const p = sides[s], o = ring(p), t = (a - view.az) * RAD, r = Math.cos(el * RAD); p.sun.style.transform = `translate(${o.cx + o.rx * r * Math.sin(t)}px, ${o.cy + o.ry * r * Math.cos(t)}px)`; const l = p.sky.querySelector('line'); if (l) { l.setAttribute('x1', o.cx + o.rx * r * Math.sin(t)); l.setAttribute('y1', o.cy + o.ry * r * Math.cos(t)); } }
function rings() {
  for (const p of Object.values(sides)) { const o = ring(p), n = (180 - view.az) * RAD, x = o.cx + o.rx * Math.sin(n), y = o.cy + o.ry * Math.cos(n); p.sky.innerHTML = `<ellipse cx="${o.cx}" cy="${o.cy}" rx="${Math.max(0, o.rx)}" ry="${Math.max(0, o.ry)}"/><line x2="${o.cx}" y2="${o.cy}"/><text x="${x}" y="${y}" stroke="var(--bg)" stroke-width="5" paint-order="stroke">N</text>`; }
  suns();
}
function suns() { for (const s in SIDES) place(s, az(now()[s][0]), now()[s][1]); moment(); }

/* ---- the scene ---- */
let scene = null;
function moment() { // the third map, where its sun is right now
  const k = ease(go.u), {from, to} = path(), a = lit('t', from), b = lit('ct', to), noon = Math.min(Math.min(1, Math.abs(to - from) / 180) * 30, Math.max(0, 88 - Math.max(a.sun[1], b.sun[1])));
  sides.go.e.style.setProperty('--k', k * 100 + '%'); place('go', from + (to - from) * k, a.sun[1] + (b.sun[1] - a.sun[1]) * k + Math.sin(Math.PI * k) * noon); scene?.light(2, a, b, k); if (document.activeElement !== $('#at') || go.on) $('#at').value = Math.round(go.u * 1000);
}
function light() { scene?.light(0, lit('t')); scene?.light(1, lit('ct')); suns(); }
function changed(s, d, el) { // one side has a new sun, and the other follows unless it is on its own
  const n = now(); n[s] = [turn(Math.round(d)), clamp(Math.round(el), LOW, HIGH)]; if (n.link) n[other(s)] = [opposite(n[s][0], n.link), n[s][1]]; light(); draw(); save();
}
function frame(t) {
  requestAnimationFrame(frame); const dt = Math.min(t - go.last, 100); go.last = t; if (!go.on || !scene || !loaded || document.hidden) return;
  if (performance.now() - go.touched > 300000) { go.on = false; return playing(); } // nobody has been here for five minutes
  if (go.rest > 0) { go.rest -= dt; if (go.rest > 0) return; if (go.u >= 1) { if (ui.back) go.dir = -1; else { go.u = 0; go.dir = 1; go.rest = 600; return moment(); } } else if (go.u <= 0) go.dir = 1; }
  go.u = clamp(go.u + go.dir * dt / 1000 / ui.length, 0, 1); if (go.u === 0 || go.u === 1) go.rest = 700; moment();
}
let loaded = false, asked = 0;
async function open(m) {
  const my = ++asked; loaded = false; ui.map = m; ui.level = 'upper'; if (location.hash !== '#' + m) history.replaceState(null, '', '#' + m); document.title = `Lighting on ${MAPS[m].name}: CS2 Guide`; draw(); light(); { const t = $('#maps'), b = $(`[data-map=${m}]`); t.scrollLeft = b.offsetLeft - t.offsetLeft - t.clientWidth / 2 + b.offsetWidth / 2; } if (!scene) return;
  $('#wait').textContent = `Setting up ${MAPS[m].name}`;
  try { await scene.loadMap(m); if (my !== asked) return; scene.setLevel(ui.level); loaded = true; $('#wait').textContent = ''; } catch (e) { console.error(e); if (my === asked) $('#wait').textContent = `${MAPS[m].name} did not load. Press its name to try again.`; }
}

/* ---- presses and drags ---- */
let gone = 0; function toast(t) { const e = $('#toast'); e.textContent = t; e.classList.add('on'); clearTimeout(gone); gone = setTimeout(() => e.classList.remove('on'), 3200); }
const text = () => Object.entries(all).map(([m, v]) => { const keep = ui.map, one = s => `${SIDES[s]} sun ${v[s][0]}° (${word(v[s][0])}), ${v[s][1]}° high`; ui.map = m; const {way} = path(); ui.map = keep; return `${MAPS[m].name}: ${one('t')}; ${one('ct')}; passes ${way}`; }).join('\n');
for (const e of ['pointerdown', 'pointermove', 'keydown', 'wheel']) addEventListener(e, () => { go.touched = performance.now(); }, {passive:true, capture:true});
document.addEventListener('click', async ev => {
  const b = ev.target.closest('button'), d = b?.dataset; if (!d) return; const n = now();
  if (d.map) { if (d.map !== ui.map || !loaded) open(d.map); return; }
  if ('play' in d) { go.on = !go.on; go.rest = 0; return playing(); }
  if (d.length) { ui.length = +d.length; save(); return draw(); }
  if (d.back) { ui.back = d.back === 'true'; if (!ui.back) go.dir = 1; save(); return draw(); }
  if (d.way) { n.way = d.way; moment(); save(); return draw(); }
  if ('link' in d) { n.link = n.link ? '' : 'across'; if (n.link) changed('t', ...n.t); save(); return draw(); }
  if (d.how) { n.link = d.how; return changed('t', ...n.t); }
  if (d.set) { const height = n.t[1]; all[ui.map] = d.set === 'site' ? site() : fromGame(ui.map, height); light(); draw(); return save(); }
  if (d.cam) { ui.cam = d.cam; scene?.setView(d.cam); return draw(); }
  if (d.level) { ui.level = d.level; scene?.setLevel(d.level); return draw(); }
  if (d.mode) { ui.mode = root.dataset.theme = d.mode; try { localStorage.setItem('theme', d.mode); } catch {} colours(); light(); return draw(); }
  if ('reset' in d) return scene?.reset();
  if ('copy' in d) { try { await navigator.clipboard.writeText(text()); toast('Copied the directions of all ten maps. Paste them to Claude to put them on the site.'); } catch { toast('This browser did not allow copying.'); } }
});
document.addEventListener('input', ev => {
  const i = ev.target; if (i.id === 'at') { go.on = false; go.u = i.value / 1000; playing(); return moment(); }
  const {of:s, what} = i.dataset; if (!s || i.value === '' || i.type === 'number' && what === 'up' && (+i.value < LOW || +i.value > HIGH)) return; const [d, el] = now()[s]; what === 'dir' ? changed(s, +i.value, el) : changed(s, d, +i.value);
});
document.addEventListener('focusout', ev => { if (ev.target.type === 'number') setTimeout(draw); });
for (const s in SIDES) {
  const p = sides[s]; let held = null;
  p.sun.addEventListener('pointerdown', e => { if (e.button) return; e.preventDefault(); p.sun.setPointerCapture(e.pointerId); const r = p.sun.getBoundingClientRect(); held = {x:e.clientX - r.left - r.width / 2, y:e.clientY - r.top - r.height / 2}; p.sun.classList.add('held'); });
  p.sun.addEventListener('pointermove', e => { if (!held) return; const b = p.map.getBoundingClientRect(), o = ring(p), u = (e.clientX - held.x - b.left - o.cx) / o.rx, v = (e.clientY - held.y - b.top - o.cy) / o.ry, r = Math.hypot(u, v); changed(s, r < .02 ? now()[s][0] : 180 - view.az - Math.atan2(u, v) / RAD, Math.acos(Math.min(1, r)) / RAD); });
  for (const t of ['pointerup', 'pointercancel', 'lostpointercapture']) p.sun.addEventListener(t, () => { held = null; p.sun.classList.remove('held'); });
}
addEventListener('hashchange', () => { const m = location.hash.slice(1); if (MAPS[m] && m !== ui.map) open(m); });

build(); colours(); { const m = location.hash.slice(1); if (MAPS[m]) ui.map = m; }
try {
  scene = Maquette.create({canvas:$('#scene'), labels:document.createElement('div'), panes:Object.values(sides).map(p => p.face), theme:LOOK('t'), reducedMotion:matchMedia('(prefers-reduced-motion: reduce)').matches});
  scene.setPads({left:16, right:16, top:34, bottom:22}); scene.on('view', v => { if (Math.abs(v.az - view.az) + Math.abs(v.el - view.el) > .01) { Object.assign(view, v); rings(); } });
} catch (e) { console.error(e); $('#wait').textContent = 'This browser can\'t draw the maps in 3D.'; }
new ResizeObserver(rings).observe($('#lab')); playing(); rings(); open(ui.map); requestAnimationFrame(frame);
