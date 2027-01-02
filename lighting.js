'use strict';
// A page to try out the sun over each map. It goes the way the real one does: up on one side, highest at noon, down on the other, as on a day in spring or autumn. You choose the time of day for each side, and how that path lies over the map. Which way is north does not matter here.
const $ = s => document.querySelector(s), root = document.documentElement, clamp = (v, a, b) => Math.min(b, Math.max(a, v)), round = d => ((d % 360) + 360) % 360, RAD = Math.PI / 180;
// sun: where the sun stands in the game itself, [compass direction, height], from light_environment in the map files. Train has one that is switched off.
const MAPS = {
  mirage:{name:'Mirage', sun:[312, 60]}, dust2:{name:'Dust II', sun:[227, 50]}, inferno:{name:'Inferno', sun:[52, 63]}, nuke:{name:'Nuke', sun:[244, 60]}, ancient:{name:'Ancient', sun:[227, 50]},
  anubis:{name:'Anubis', sun:[195, 61]}, cache:{name:'Cache', sun:[154, 45]}, overpass:{name:'Overpass', sun:[200, 52]}, train:{name:'Train', sun:[54, 15], off:true}, vertigo:{name:'Vertigo', sun:[216, 62]},
};
const SIDES = {t:'T', ct:'CT'}, LOW = 10, FLOORS = ['nuke', 'train', 'vertigo'], LENGTHS = [1.4, 3, 6, 12], other = s => s === 't' ? 'ct' : 't';

/* ---- the sun ---- */
// time in hours, noon 12. turn: how far the path is turned over the map, clockwise from above; at 0 the noon sun stands at the bottom of the map. top: how high it is at noon.
// Day and night are equally long here, so the path is a circle round the map, tilted by 90 - top, that it goes along at 15 degrees an hour.
function sunAt({time, turn, top}) { const h = (time - 12) * 15 * RAD, t = top * RAD; return {az:-turn - Math.atan2(Math.sin(h), Math.cos(t) * Math.cos(h)) / RAD, el:Math.asin(Math.sin(t) * Math.cos(h)) / RAD}; } // az as in looks.js
const reach = top => Math.acos(clamp(Math.sin(LOW * RAD) / Math.sin(top * RAD), 0, 1)) / RAD / 15; // hours either side of noon with the sun at least LOW high. Below that nearly all of a map is in the shade of its walls
function through(az, el, late, top = 55) { top = Math.max(top, Math.ceil(el) + 2); const h = Math.acos(Math.sin(el * RAD) / Math.sin(top * RAD)) / RAD / 15, time = 12 + (late ? h : -h); return {time, top, turn:round(sunAt({time, turn:0, top}).az - az)}; } // the path that puts the sun there
// Low sunlight comes through more air, which takes out blue first and then green (air mass after Kasten and Young). The looks are made for one height, so this is the difference from that one; and the eye gets used to most of the change in brightness.
const mass = el => 1 / (Math.sin(el * RAD) + .50572 * (el + 6.07995) ** -1.6364), TAU = [.1, .17, .31];
const lin = v => v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4, hex = v => Math.round(255 * clamp(v <= .0031308 ? v * 12.92 : 1.055 * v ** (1 / 2.4) - .055, 0, 1)).toString(16).padStart(2, '0');
function sunlit(look, {az, el}) {
  const own = look.sun[1], more = mass(el) - mass(own), c = [1, 3, 5].map((i, k) => lin(parseInt(look.key.slice(i, i + 2), 16) / 255) * Math.exp(-TAU[k] * more)), most = Math.max(...c);
  return {...look, sun:[az, el], key:'#' + c.map(v => hex(v / most)).join(''), power:look.power * most * (Math.sin(own * RAD) / Math.sin(el * RAD)) ** .6};
}

/* ---- what you have chosen, kept in this browser ---- */
// for each map: the sun of t and ct, {time, turn, top}; link: both on one path, as long before noon as the other is after it
const pair = (t, link = true) => ({t, ct:{...t, time:24 - t.time}, link});
function fromGame(m) { const [d] = MAPS[m].sun, early = d < 180, a = {time:early ? 8 : 16, turn:0, top:55}; a.turn = round(sunAt(a).az - (180 - d)); return pair({...a, turn:Math.round(a.turn) % 360, time:16}); } // the sun of the game is the morning one, CT, where the site has its morning, and the evening one elsewhere
const site = () => ({t:through(...THEMES.t.dark.sun, true), ct:through(...THEMES.ct.dark.sun, false), link:false});
const good = v => v && ['t', 'ct'].every(s => v[s] && ['time', 'turn', 'top'].every(k => Number.isFinite(v[s][k])));
let kept = {}; try { kept = JSON.parse(localStorage.getItem('sun-path')) || {}; } catch {}
const all = Object.fromEntries(Object.keys(MAPS).map(m => [m, good(kept.maps?.[m]) ? kept.maps[m] : fromGame(m)]));
const ui = {map:'mirage', cam:'3d', level:'upper', length:LENGTHS.includes(kept.length) ? kept.length : 3, back:kept.back !== false, mode:root.dataset.theme};
const save = () => { try { localStorage.setItem('sun-path', JSON.stringify({maps:all, length:ui.length, back:ui.back})); } catch {} };
const now = () => all[ui.map], LOOK = s => THEMES[s][ui.mode], lit = s => sunlit(LOOK(s), sunAt(now()[s]));

/* ---- the sun between the two sides: along its path, by way of noon ---- */
function midway(k) { const {t, ct} = now(), mix = (a, b) => a + (b - a) * k, d = round(ct.turn - t.turn + 180) - 180; return {time:mix(t.time, ct.time), turn:t.turn + d * k, top:mix(t.top, ct.top)}; }
const ease = t => t < .5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2; // as on the site
const go = {u:0, dir:1, rest:600, on:!matchMedia('(prefers-reduced-motion: reduce)').matches, last:0, touched:performance.now()};

/* ---- the page ---- */
const sides = Object.fromEntries(['t', 'ct', 'go'].map(s => { const e = $(`.side[data-side=${s}]`); return [s, {e, map:e.querySelector('.map'), face:e.querySelector('.face'), dial:e.querySelector('.dial'), sky:e.querySelector('.sky'), sun:e.querySelector('.sun')}]; }));
const seg = (k, o, cur, name) => `<div class="seg" role="group" aria-label="${name}">${(Array.isArray(o) ? o : Object.entries(o)).map(([v, n]) => `<button data-${k}="${v}" aria-pressed="${v === String(cur)}">${n}</button>`).join('')}</div>`;
const press = (k, cur) => document.querySelectorAll(`[data-${k}]`).forEach(b => b.setAttribute('aria-pressed', b.dataset[k] === String(cur)));
function build() {
  $('#maps').innerHTML = Object.entries(MAPS).map(([m, o]) => `<button data-map="${m}"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="7"/><circle class="t" r="2.6"/><circle class="ct" r="2.6"/></svg>${o.name}</button>`).join('');
  for (const s in SIDES) $('#set-' + s).innerHTML = [['time', 'Time', 0, 24, .05, 'Time of day'], ['turn', 'Turn path', 0, 359, 1, 'How far the path of the sun is turned'], ['top', 'Noon height', 35, 80, 1, 'Height of the sun at noon']].map(([k, n, a, b, by, say]) => `<label class="field"><span class="of">${n}</span><output data-out="${s}-${k}"></output><input type="range" min="${a}" max="${b}" step="${by}" data-of="${s}" data-what="${k}" aria-label="${say}, ${SIDES[s]} side"></label>`).join('');
  $('#set-go').innerHTML = `<div class="play"><button class="plain" data-play></button><input type="range" id="at" min="0" max="1000" aria-label="How far from T to CT"><output id="clock"></output></div>
    <div class="row">${seg('length', LENGTHS.map(l => [String(l), `${l} s`]), ui.length, 'How long it takes')}${seg('back', {true:'There and back', false:'T to CT only'}, ui.back, 'What repeats')}</div>`;
  $('#both').innerHTML = `<button class="switch" role="switch" data-link><i></i>Keep the sides opposite</button><span class="hint"></span>
    <div class="end"><button class="plain" data-set="game">Direction from the game</button><button class="plain" data-set="site">As on the site now</button><button class="plain" data-copy>Copy all maps</button></div>`;
  $('[data-length="1.4"]').title = 'As fast as on the site';
}
function colours() {
  for (const s in SIDES) for (const [k, v] of Object.entries({bg:LOOK(s).ground, fg:LOOK(s).line, sun:{t:{dark:'#ffb04a', light:'#e88a1a'}, ct:{dark:'#ffe2c4', light:'#f0875c'}}[s][ui.mode]})) root.style.setProperty(`--${s}-${k}`, v);
}
const clock = t => { const m = Math.round(t * 12) * 5; return `${Math.floor(m / 60)}:${String(m % 60).padStart(2, '0')}`; };
function draw() {
  const n = now(), m = MAPS[ui.map]; press('map', ui.map); press('length', ui.length); press('back', ui.back);
  for (const s in SIDES) { const r = reach(n[s].top), time = $(`[data-of=${s}][data-what=time]`); time.min = 12 - r; time.max = 12 + r; for (const k of ['time', 'turn', 'top']) { const i = $(`[data-of=${s}][data-what=${k}]`), v = k === 'time' ? clock(n[s].time) : `${Math.round(n[s][k])}°`; i.value = n[s][k]; i.setAttribute('aria-valuetext', v); $(`[data-out=${s}-${k}]`).textContent = v; } }
  $('[data-link]').setAttribute('aria-checked', n.link);
  for (const b of document.querySelectorAll('[data-map]')) for (const s in SIDES) { const a = sunAt(all[b.dataset.map][s]).az * RAD, c = b.querySelector('.' + s); c.setAttribute('cx', 8 + 7 * Math.sin(a)); c.setAttribute('cy', 8 + 7 * Math.cos(a)); }
  $('[data-set=game]').title = m.off ? 'The game has this sun switched off on Train' : `Turns the path so that one of the two suns shines from where it does in the game on ${m.name}`;
  $('.hint').textContent = 'Drag a sun along its path, or the ring to turn the path. Drag a map to look round.';
  $('#view').innerHTML = (FLOORS.includes(ui.map) ? seg('level', {upper:'Upper', lower:'Lower'}, ui.level, 'Floor') : '') + seg('cam', {'3d':'3D', top:'Top down'}, ui.cam, 'Camera') + `<button class="plain" data-reset>Reset view</button>` + seg('mode', {dark:'Dark', light:'Light'}, ui.mode, 'Page');
}
const playing = () => { $('[data-play]').textContent = go.on ? 'Pause' : 'Play'; };

/* ---- the small sky beside each map: the ground with the map on it, and the path of the sun over it ---- */
const view = {az:11, el:47};
function dome(p) { const W = p.dial.clientWidth, v = clamp(view.el, 5, 90) * RAD; return {cx:W / 2, cy:W / 2, r:Math.max(1, W / 2 - 12), up:Math.cos(v), flat:Math.sin(v)}; }
function spot(o, a, el, k = 1) { const t = (a - view.az) * RAD, c = Math.cos(el * RAD) * k, f = c * Math.cos(t), z = Math.sin(el * RAD) * k; return {x:o.cx + o.r * c * Math.sin(t), y:o.cy + o.r * (f * o.flat - z * o.up)}; }
const stand = (o, v) => { const {az, el} = sunAt(v); return spot(o, az, el); }, line = q => 'M' + q.map(p => p.x.toFixed(1) + ' ' + p.y.toFixed(1)).join('L');
function place(s, v) {
  const p = sides[s], o = dome(p), at = stand(o, v), way = (a, b) => line(Array.from({length:41}, (_, i) => stand(o, {...v, time:a + (b - a) * i / 40}))), r = reach(v.top); p.sun.style.transform = `translate(${at.x}px, ${at.y}px)`;
  const q = k => p.sky.querySelector(k); if (!q('.day')) return; q('.all').setAttribute('d', way(6, 18)); q('.day').setAttribute('d', way(12 - r, 12 + r)); q('.fall').setAttribute('d', line([at, {x:o.cx, y:o.cy}]));
}
function skies() {
  const hull = scene?._.M?.hull?.upper?.slice(0, 80).filter((_, i) => i % 2 === 0) || [], far = Math.max(1, ...hull.map(v => Math.hypot(v.x, v.z)));
  for (const p of Object.values(sides)) { const o = dome(p), map = hull.map(v => spot(o, Math.atan2(v.x, v.z) / RAD, 0, .45 * Math.hypot(v.x, v.z) / far)); p.sky.innerHTML = `<ellipse cx="${o.cx}" cy="${o.cy}" rx="${o.r}" ry="${o.r * o.flat}"/>${map.length ? `<path class="tiny" d="${line(map)}Z"/>` : ''}<path class="fall"/><path class="all"/><path class="day"/>`; }
  suns();
}
function suns() { for (const s in SIDES) place(s, now()[s]); moment(); }

/* ---- the scene ---- */
let scene = null;
function moment() { // the third map, where its sun is right now
  const k = ease(go.u), v = midway(k), sun = sunAt(v); sides.go.e.style.setProperty('--k', k * 100 + '%'); place('go', v); $('#clock').textContent = clock(v.time);
  scene?.light(2, sunlit(LOOK('t'), sun), sunlit(LOOK('ct'), sun), k); if (document.activeElement !== $('#at') || go.on) $('#at').value = Math.round(go.u * 1000);
}
function light() { scene?.light(0, lit('t')); scene?.light(1, lit('ct')); suns(); }
function changed(s, to) { // one side has a new sun, and the other follows unless it is on its own
  const n = now(), v = {...n[s], ...to}; v.turn = round(v.turn); v.top = clamp(v.top, 35, 80); const r = reach(v.top); v.time = clamp(v.time, 12 - r, 12 + r);
  n[s] = v; if (n.link) n[other(s)] = {...v, time:24 - v.time}; light(); draw(); save();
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
  try { await scene.loadMap(m); if (my !== asked) return; scene.setLevel(ui.level); loaded = true; $('#wait').textContent = ''; skies(); } catch (e) { console.error(e); if (my === asked) $('#wait').textContent = `${MAPS[m].name} did not load. Press its name to try again.`; }
}

/* ---- presses and drags ---- */
let gone = 0; function toast(t) { const e = $('#toast'); e.textContent = t; e.classList.add('on'); clearTimeout(gone); gone = setTimeout(() => e.classList.remove('on'), 3200); }
const text = () => Object.entries(all).map(([m, v]) => `${MAPS[m].name}: ${Object.keys(SIDES).map(s => { const {az, el} = sunAt(v[s]); return `${SIDES[s]} ${clock(v[s].time)}, path turned ${Math.round(v[s].turn)}°, noon height ${Math.round(v[s].top)}°, sun:[${Math.round(round(az + 180) - 180)}, ${Math.round(el)}]`; }).join('; ')}`).join('\n');
for (const e of ['pointerdown', 'pointermove', 'keydown', 'wheel']) addEventListener(e, () => { go.touched = performance.now(); }, {passive:true, capture:true});
document.addEventListener('click', async ev => {
  const b = ev.target.closest('button'), d = b?.dataset; if (!d) return; const n = now();
  if (d.map) { if (d.map !== ui.map || !loaded) open(d.map); return; }
  if ('play' in d) { go.on = !go.on; go.rest = 0; return playing(); }
  if (d.length) { ui.length = +d.length; save(); return draw(); }
  if (d.back) { ui.back = d.back === 'true'; if (!ui.back) go.dir = 1; save(); return draw(); }
  if ('link' in d) { n.link = !n.link; if (n.link) changed('t', {}); save(); return draw(); }
  if (d.set) { all[ui.map] = d.set === 'site' ? site() : fromGame(ui.map); light(); draw(); return save(); }
  if (d.cam) { ui.cam = d.cam; scene?.setView(d.cam); return draw(); }
  if (d.level) { ui.level = d.level; scene?.setLevel(d.level); return draw(); }
  if (d.mode) { ui.mode = root.dataset.theme = d.mode; try { localStorage.setItem('theme', d.mode); } catch {} colours(); light(); return draw(); }
  if ('reset' in d) return scene?.reset();
  if ('copy' in d) { try { await navigator.clipboard.writeText(text()); toast('Copied the sun of all ten maps. Paste them to Claude to put them on the site.'); } catch { toast('This browser did not allow copying.'); } }
});
document.addEventListener('input', ev => {
  const i = ev.target; if (i.id === 'at') { go.on = false; go.u = i.value / 1000; playing(); return moment(); }
  const {of:s, what} = i.dataset; if (s) changed(s, {[what]:+i.value});
});
for (const s in SIDES) { // on the small sky: the sun goes along its path, anything else turns the path
  const p = sides[s]; let held = null; const at = e => { const b = p.dial.getBoundingClientRect(); return {x:e.clientX - b.left, y:e.clientY - b.top}; }, angle = (o, q) => Math.atan2(q.x - o.cx, (q.y - o.cy) / o.flat) / RAD;
  p.dial.addEventListener('pointerdown', e => { if (e.button) return; e.preventDefault(); p.dial.setPointerCapture(e.pointerId); const q = at(e), o = dome(p), sun = stand(o, now()[s]), on = Math.hypot(q.x - sun.x, q.y - sun.y) < 22; held = on ? {x:q.x - sun.x, y:q.y - sun.y} : {a:angle(o, q)}; p.dial.classList.add('held'); });
  p.dial.addEventListener('pointermove', e => {
    if (!held) return; const q = at(e), o = dome(p), v = now()[s]; if ('a' in held) { const a = angle(o, q), d = round(a - held.a + 180) - 180; held.a = a; return changed(s, {turn:v.turn - d}); }
    const r = reach(v.top); let best = v.time, least = Infinity; for (let i = 0; i <= 240; i++) { const time = 12 - r + 2 * r * i / 240, c = stand(o, {...v, time}), far = Math.hypot(c.x - q.x + held.x, c.y - q.y + held.y) + Math.abs(time - v.time) * 1.5; if (far < least) { least = far; best = time; } } changed(s, {time:best}); // where the path crosses itself on the page, it stays on the part it is on
  });
  for (const t of ['pointerup', 'pointercancel', 'lostpointercapture']) p.dial.addEventListener(t, () => { held = null; p.dial.classList.remove('held'); });
}
addEventListener('hashchange', () => { const m = location.hash.slice(1); if (MAPS[m] && m !== ui.map) open(m); });

build(); colours(); { const m = location.hash.slice(1); if (MAPS[m]) ui.map = m; }
try {
  scene = Maquette.create({canvas:$('#scene'), labels:document.createElement('div'), panes:Object.values(sides).map(p => p.face), theme:LOOK('t'), reducedMotion:matchMedia('(prefers-reduced-motion: reduce)').matches});
  scene.setPads({left:16, right:16, top:34, bottom:22}); scene.on('view', v => { if (Math.abs(v.az - view.az) + Math.abs(v.el - view.el) > .01) { Object.assign(view, v); skies(); } });
} catch (e) { console.error(e); $('#wait').textContent = 'This browser can\'t draw the maps in 3D.'; }
new ResizeObserver(skies).observe($('#lab')); playing(); skies(); open(ui.map); requestAnimationFrame(frame);
