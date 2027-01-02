'use strict';
const D = window.OPENING_BOOK, $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];

const MAPS = {
  mirage:   {name:'Mirage'},
  dust2:    {name:'Dust II'},
  inferno:  {name:'Inferno'},
  nuke:     {name:'Nuke'},
  ancient:  {name:'Ancient'},
  anubis:   {name:'Anubis'},
  cache:    {name:'Cache'},
  overpass: {name:'Overpass', old:true},
  train:    {name:'Train', old:true},
  vertigo:  {name:'Vertigo', old:true},
};
const TYPES = {smoke:'Smoke', molotov:'Molotov', flash:'Flash', he:'HE'}, MANY = {smoke:'Smokes', molotov:'Molotovs', flash:'Flashes', he:'HEs'};
const SIDES = {t:'T', ct:'CT'};
// what the team could afford. Full buys come first; the rest have their own counts, since a spot or a throw that is good with rifles may not be with pistols
const BUYS = {full:'Full buy', half:'Half buy', eco:'Eco', pistol:'Pistol'}, BUYIN = {full:'full buys', half:'half buys', eco:'ecos', pistol:'pistol rounds'};
const FULL = 'demos' in D.totals; // the larger data set: every repeated lineup, first-contact positions, clips

const st = {map:'mirage', side:'t', view:'positions', pos:null, hold:null, place:null, id:null, type:'all', q:'', spawn:false, block:false, level:'upper', want:'upper', cam:'3d', by:'used', buy:'full', hot:null, over:null, callouts:false};
try { st.callouts = localStorage.getItem('callouts') === 'on'; } catch {}
const M = () => D.maps['de_' + st.map], S = () => M().sides[st.side].on[st.buy], P = () => st.hold != null ? held()[st.hold] : S().pos[st.pos], spotOpen = () => st.pos != null || st.hold != null, // a numbered position, or one of the quiet dots
   LU = id => all(st.map).find(l => l.id === id);

/* Most used first. It is the one order that two halves of the matches agree on (0.99, against 0.2 for rounds won). Win rates differ by about 1.5 points from spot to spot and luck alone moves each by about 3,
   so a list of the best winners is mostly chance: it is an order of its own, not the numbers on the map. Use does not go with winning either, so no mix of the two predicts unseen matches better. */
for (const m of Object.values(D.maps)) for (const side of Object.values(m.sides)) {
  // a spot keeps its name, place and pictures on every buy; the numbers are that buy's own
  const spots = new Map([...side.pos, ...(side.extra || [])].map(p => [p.c, p])); side.on = {full:side};
  for (const b of Object.keys(BUYS).slice(1)) { const o = side.buys?.[b]; side.on[b] = {base:side.base, rounds:0, games:0, ...o, pos:(o?.pos || []).map(p => { const at = spots.get(p.c), was = at.sees?.[0]?.[0], [now, often] = p.sees[0] || []; // when most first enemies come from somewhere else on this buy, say so
    return {...at, held:null, either:[], mates:null, two:0, ...p, ...(was && now !== was && {role:at.role.split(';')[0].replace(/\.$/, '') + (often >= .5 && p.n >= 40 ? `; the first enemy is usually around ${now}.` : '.')})}; })}; }
  for (const s of Object.values(side.on)) s.pos.sort((a, b) => b.used - a.used || b.pick - a.pick);
}
// the order on show, as places in that list: an address keeps meaning the same position whichever way the list is ordered
const perRound = p => p.kills / p.n_player;
// rounds won above the side's average. From few rounds that is mostly luck, so it is pulled toward the average
const lift = (q, base) => (q.win - base) * .04 ** 2 / (.04 ** 2 + (q.ci / 1.96) ** 2);
function ranking() { const ps = S().pos, o = ps.map((p, i) => i); return order() === 'kills' ? o.sort((a, b) => perRound(ps[b]) - perRound(ps[a])) : order() === 'won' ? o.sort((a, b) => lift(ps[b], S().base) - lift(ps[a], S().base)) : o; }

/* who plays with whom. CT: spots one player picks between, and how often anyone is at one of them. T: how many usually play a spot together */
const DOUBLE = 1 / 3, HELP = .05; // two players this often is worth a word. A rarer move to help says more about chance than about the spot
const planned = () => st.side === 'ct' && S().pos.some(p => p.held != null);
const order = () => st.by === 'setup' && !planned() ? 'used' : st.by; // only CTs have a setup to show, and only where enough rounds were followed
const either = p => (p.either || []).map(c => S().pos.findIndex(q => q.c === c)).filter(i => i >= 0);
const rarely = p => either(p).length > 1 ? 'rarely two at once' : 'rarely both';
// who a T is with: [alone, with one teammate, with two or more], as shares. No spot is mostly played alone, and a typical one is in 13% of rounds, so alone is named from 30%
const crowd = p => { if (!p.mates || p.n_player < 40) return null; const [a, b, c] = p.mates; return a >= .3 ? ['alone', 'Often alone', a] : b > c ? ['pair', 'Often with one teammate', b] : ['team', `${c >= .5 ? 'Usually' : 'Often'} 3 or more together`, c]; };
const crowdLine = p => { const c = crowd(p); return c ? ` <em>${c[1]}, ${pct(c[2])}</em>` : ''; };
const pack = (p, when) => !p.mates ? '' : `${when}, a player here is alone ${pct(p.mates[0])} of the time, with one teammate ${pct(p.mates[1])}, and with two or more ${pct(p.mates[2])}.`;
const jobs = () => S().pos.map((p, i) => [i, ...either(p)].sort((a, b) => a - b)).filter((g, i) => g[0] === i).sort((a, b) => S().pos[b[0]].held - S().pos[a[0]].held);
// the faint lines. CT: from this spot a player moves to the other when several Ts are near it, in this share of the rounds it is held. T: both are often played at the same time, in this share of all rounds
const ties = () => (S().links || []).filter(l => st.side === 't' || l[2] >= HELP).map(([a, b, r]) => [a, b].map(c => S().pos.findIndex(p => p.c === c)).concat(r)).filter(l => l[0] >= 0 && l[1] >= 0);
// the ones to draw. Who a CT goes to help only says something about the spot they leave, so those wait until it is open
const tiesDrawn = () => st.side === 't' ? ties().filter((l, i, o) => !o.slice(0, i).some(k => k[0] === l[1] && k[1] === l[0])) : ties().filter(l => l[0] === st.pos);
const tied = i => ties().filter(l => l[0] === i || l[1] === i && st.side === 't').map(l => [l[0] === i ? l[1] : l[0], l[2]]).sort((a, b) => b[1] - a[1]);
// the lines on the map: each spot to the nearest one already joined, so three spots get two lines
function joins() {
  const ps = S().pos, far = (a, b) => Math.hypot(ps[a].x - ps[b].x, ps[a].y - ps[b].y, ps[a].z - ps[b].z), out = [];
  for (const g of st.side === 'ct' ? jobs() : []) for (const on = [g[0]], off = g.slice(1); off.length;) {
    const [a, b] = on.flatMap(a => off.map(b => [a, b])).sort((x, y) => far(...x) - far(...y))[0]; out.push([a, b]); on.push(b); off.splice(off.indexOf(b), 1);
  }
  return out;
}

/* ---- small helpers ---- */
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const num = n => String(n).replace(/\B(?=(\d{3})+$)/g, ','), pct = v => Math.round(v * 100) + '%', pm = v => '±' + Math.max(1, Math.round(v * 100));
const clock = s => { const r = Math.max(0, 115 - Math.round(s)); return `${Math.floor(r / 60)}:${String(r % 60).padStart(2, '0')}`; };
const words = s => s.toLowerCase().normalize('NFD').replace(/[^a-z0-9 ]/g, ' ').split(/\s+/).filter(Boolean);
const slug = s => words(s).join('-'), cap = s => s[0].toUpperCase() + s.slice(1);
const plural = (n, one, many = one + 's') => `${num(n)} ${n === 1 ? one : many}`;
const isLow = z => M().ov.low != null && z < M().ov.low;
// Two-floor maps: "upper" is the whole building, "lower" lifts the top floor off. Only points you can see on that floor are drawn.
const under = (x, y, z) => isLow(z) && (scene?.covered ? scene.covered(x, y, z) : true);
const onFloor = (x, y, z) => flat || M().ov.low == null || (st.level === 'lower' ? isLow(z) : !under(x, y, z));
// the floor to open on: the lower one only when everything chosen is down there and some of it is hidden from above
function autoFloor() {
  if (M().ov.low == null) return 'upper';
  const l = st.id && LU(st.id), p = !l && st.view === 'positions' && spotOpen() ? P() : null, g = !l && !p && st.place ? places().find(o => o.key === st.place) : null;
  const pts = l ? [l.stand, l.land] : p ? [[p.x, p.y, p.z]] : g ? [[g.x, g.y, g.z]] : [];
  if (flat && pts.length) return isLow(pts[pts.length - 1][2]) ? 'lower' : 'upper';
  return !pts.length ? st.want : pts.every(q => isLow(q[2])) && pts.some(q => under(...q)) ? 'lower' : 'upper';
}

// the data set writes team names in lower case; these are the ones a capital letter per word gets wrong
const TEAMS = {'1win':'1win','3dmax':'3DMAX','9z':'9z',b8:'B8',betboom:'BetBoom',big:'BIG',faze:'FaZe',flyquest:'FlyQuest',fnatic:'fnatic',furia:'FURIA',fut:'FUT',g2:'G2',gamerlegion:'GamerLegion',heroic:'HEROIC',m80:'M80',mibr:'MIBR',mouz:'MOUZ','ninjas in pyjamas':'Ninjas in Pyjamas',nrg:'NRG',pain:'paiN',parivision:'PARIVISION','passion ua':'Passion UA','red canids':'RED Canids','the mongolz':'The MongolZ',tyloo:'TYLOO','virtus pro':'Virtus.pro'};
const team = s => TEAMS[s] || s.replace(/(^|\s)[a-z]/g, c => c.toUpperCase());

/* ---- one shape for every lineup, whichever data set is loaded ----
   place: where it lands, from: where it is thrown, uses: rounds it was thrown in */
const ready = {};
// rounds it was thrown in on the buy in view, how many of those were won, and the margin
const used3 = l => l.buy ? l.buy[st.buy] || [0, 0, 0] : [l.uses, l.win, l.ci], count = l => l.buy ? used3(l)[0] : l.count;
function lineups(map = st.map) {
  const key = map + st.buy; if (!ready[key]) ready[key] = all(map).filter(l => !l.buy || count(l) >= RARELY || l.spawn && count(l)).sort((a, b) => count(b) - count(a));
  return ready[key];
}
const RARELY = 3; // a lineup seen in fewer rounds than this on a buy is not a habit there
const every = {};
function all(map) {
  if (every[map]) return every[map].slice();
  const m = D.maps['de_' + map], uses = {}, best = {};
  if (!m.targets) for (const s of Object.values(m.sides)) for (const p of s.pos) for (const q of p.lineups) {
    uses[q.id] = (uses[q.id] || 0) + q.uses;
    if (!best[q.id] || q.uses > best[q.id].uses) best[q.id] = q;
  }
  for (const l of m.lineups) {
    const x = l.name.match(/^(.*?) (smoke|molotov|flash|HE)( lob)?\b,?\s*(.*)$/i) || [, l.name, TYPES[l.type], '', ''];
    l.place = m.targets ? m.targets[l.target] : x[1];
    l.from = cap((x[4] || '').replace(/^from (the )?/i, '').replace(/\s*\(\d+\)$/, '') || (m.origins ? m.origins[l.origin] : l.place));
    if (!m.targets) { const b = best[l.id], most = b && b.uses >= uses[l.id] * .6; // the clock only when one group of players throws most of them
      l.t25 = most ? b.t25 : null; l.t75 = most ? b.t75 : null; }
    l.count = m.targets ? l.uses : l.repeat;
    l.hay = [...words([l.name, l.place, l.from, SAID[l.type], l.spawn ? 'instant spawn' : '', l.blocks ? 'stops blocks smokes' : ''].join(' ')), words(l.place).join(''), words(l.from).join('')];
  }
  return (every[map] = m.lineups).slice();
}
const SAID = {smoke:'smokes', molotov:'molotovs fire moly molly mollies incendiary', flash:'flashes flashbangs', he:'hes grenades nades'}; // what players type
// one letter wrong, missing, extra or swapped
function near(x, h) {
  if (x.length < 4) return false; h = h.length > x.length + 1 ? h.slice(0, x.length) : h; if (Math.abs(h.length - x.length) > 1) return false;
  let i = 0; while (i < x.length && x[i] === h[i]) i++;
  const a = x.slice(i), b = h.slice(i); return a.slice(1) === b.slice(1) || a.slice(1) === b || a === b.slice(1) || (a[0] === b[1] && a[1] === b[0] && a.slice(2) === b.slice(2));
}
function find(map, side, loose) { const w = words(st.q);
  return lineups(map).filter(l => l.side === side && (st.type === 'all' || l.type === st.type) && (!st.spawn || (st.spawn === true ? l.spawn : l.spawn === st.spawn)) && (!st.block || l.blocks) && w.every(x => l.hay.some(h => h.startsWith(x) || loose && near(x, h)))); }
const matches = () => { const f = find(st.map, st.side); return f.length || !st.q ? f : find(st.map, st.side, true); };
// the same question as if another buy were in view
const inBuy = (buy, f) => { const was = st.buy; st.buy = buy; try { return f(); } finally { st.buy = was; } };
// nothing here: say which buy, side or map does have it
const elsewhere = () => !st.q ? [] : [
  ...Object.keys(FULL ? BUYS : {full:1}).filter(b => b !== st.buy).map(b => ({b, m:st.map, s:st.side, n:inBuy(b, () => find(st.map, st.side).length)})).filter(x => x.n).slice(0, 1),
  ...Object.keys(MAPS).flatMap(m => Object.keys(SIDES).map(s => ({b:st.buy, m, s, n:find(m, s).length}))).filter(x => x.n).sort((a, b) => (b.m === st.map) - (a.m === st.map) || b.n - a.n)].slice(0, 5);
/* lineups on show: a position's own, a place's, or everything that matches */
function shown() {
  if (st.view === 'positions') return !spotOpen() ? [] : P().lineups.map(q => LU(q.id)).filter(l => st.type === 'all' || l.type === st.type);
  const f = matches(); return st.place ? f.filter(l => slug(l.place) === st.place) : f;
}
function places(ls = matches()) {
  const g = new Map();
  for (const l of ls) { const k = slug(l.place); if (!g.has(k)) g.set(k, {key:k, name:l.place, ls:[]}); g.get(k).ls.push(l); }
  for (const o of g.values()) { // stand the label on the most thrown landing, so it never floats between two spots
    const l = o.ls[0]; [o.x, o.y, o.z] = l.land; }
  return [...g.values()].sort((a, b) => count(b.ls[0]) - count(a.ls[0])); // by the most thrown lineup, as the page says
}

/* ---- how to throw it ---- */
const BTN = {left:'Left click', right:'Right click', both:'Left and right click together'};
function technique(l) {
  const b = BTN[l.btn], run = l.move !== 'stand', d = l.holdw ? `${l.move === 'walk' ? 'Shift and ' : ''}${{right:'D', left:'A', back:'S'}[l.dir] || 'W'} from spawn` : l.dir || 'forward', go = l.holdw ? 'Hold' : l.move === 'run' ? 'Run' : 'Walk';
  if (l.late) return `${run ? `${go} ${d}, jump` : 'Jump'}, ${b.toLowerCase()} ${l.late === 'top' ? 'at the top' : 'on the way down'}`;
  if (l.air) return `Jump throw holding ${l.dir}${l.btn === 'left' ? '' : ', ' + b.toLowerCase()}`;
  if (l.jump) return (run ? `${go} ${d}, jump throw` : l.crouch ? 'Crouch, jump throw' : 'Jump throw') + (l.btn === 'left' ? '' : `, ${b.toLowerCase()}`);
  return run ? `${go} ${d}, ${b.toLowerCase()}` : l.crouch ? `Crouch, ${b.toLowerCase()}` : b;
}
const startOf = l => l.runup && (l.holdw || Math.hypot(l.runup[0] - l.stand[0], l.runup[1] - l.stand[1]) < 260) ? l.runup : l.stand;
// spots.js, when present, holds teleport spots the game accepted: pros press against walls, and rounding can put you inside one
const spotOf = l => { const s = startOf(l), t = (window.SPOTS || {})[l.id]; return t && Math.hypot(t[0] - s[0], t[1] - s[1]) < 9 && Math.abs(t[2] - s[2]) < 45 ? t : [s[0], s[1], s[2] + 1]; };
const command = l => `setpos ${spotOf(l).map(v => v.toFixed(2)).join(' ')}; setang ${l.pitch.toFixed(2)} ${l.yaw.toFixed(2)} 0`;
const quality = l => l.players >= 5 && l.spread <= 30 ? 'Exact' : l.players >= 3 && l.spread <= 60 ? 'Repeatable' : 'Rough';
const QTXT = {Exact:'Many pros use this same spot and aim, and it lands in the same place.', Repeatable:'Several pros throw it nearly this way.', Rough:'Pros vary this one, so expect to adjust it.'};

/* ---- pictures ---- */
// data.js names the media host; without one, pictures and clips sit next to this page
const MEDIA = window.OPENING_BOOK.media || '', file = f => `${MEDIA}img/${st.map}/${f}.webp`, clip = f => `${MEDIA}clips/${st.map}/${f}.mp4`;
const pics = l => FULL ? {aim:file(l.id), ...(l.standpic && {stand:file(l.id + '-stand')}), ...(l.groundpic && {ground:file(l.id + '-ground')})} : {aim:file(l.id + '-aim'), stand:file(l.id + '-stand'), zoom:file(l.id + '-zoom')};
const markOf = l => l.blocks ? 'block' : l.type, MARKS = ['smoke', 'molotov', 'block', 'flash', 'he']; // a molotov thrown to set off an enemy smoke early has its own mark
const icon = t => `<i class="ic ${t}" aria-hidden="true"></i>`;

/* ---- the slab ---- */
const slab = $('#slab');
const typeBar = has => `<div class="types" role="group" aria-label="Grenade type"><button data-type="all" aria-pressed="${st.type === 'all'}">All</button>${Object.keys(TYPES).map(k => `<button data-type="${k}" aria-pressed="${st.type === k}" ${has(k) ? '' : 'disabled'}>${icon(k)}${MANY[k]}</button>`).join('')}</div>`;
function row(l, title, stat) {
  return `<li><button class="row" data-l="${l.id}"><span class="shot aim"><img loading="lazy" decoding="async" src="${pics(l).aim}" alt=""></span><span class="txt"><b>${icon(markOf(l))}${esc(title)}</b><span>${esc(technique(l))}</span><span class="dim">${stat}</span></span></button></li>`;
}
const used = l => FULL && count(l) ? `Thrown in ${plural(count(l), 'round')}` : `${plural(l.repeat, 'throw')} by ${l.players} pros`;

const buyTabs = (has = () => true, why = 'Not one of the most used spots on this buy') => FULL && S() ? `<div class="buys" role="group" aria-label="What your team bought">${Object.entries(BUYS).map(([b, n]) => `<button data-buy="${b}" aria-pressed="${b === st.buy}" ${has(b) ? '' : `disabled title="${why}"`}>${n}</button>`).join('')}</div>` : '';
function setBuy(buy) { // an open spot or place stays open where the other buy has it too
  const c = st.pos != null ? P().c : null, pos = c == null ? -1 : M().sides[st.side].on[buy].pos.findIndex(p => p.c === c), hold = st.hold != null ? sameHold(P(), buy) : -1;
  const was = st.buy; st.buy = buy; const ls = lineups().filter(l => l.side === st.side), none = {...(st.type !== 'all' && !ls.some(l => l.type === st.type) && {type:'all'}), ...(st.spawn && !ls.some(l => l.spawn) && {spawn:false}), ...(st.block && !ls.some(l => l.blocks) && {block:false})}; st.buy = was; // a filter this buy has nothing for would leave an empty page
  go({buy, pos:pos < 0 ? null : pos, hold:hold < 0 ? null : hold, id:null, ...none}, {focus:false}); if (st.place && !places().some(g => g.key === st.place)) go({place:null}, {push:false, focus:false}); $(`[data-buy=${st.buy}]`)?.focus({preventScroll:true});
}
function lineupsHTML() {
  const g = st.place && places().find(o => o.key === st.place);
  if (g) return placeHTML(g);
  const mine = lineups().filter(l => l.side === st.side), any = k => mine.some(l => l.type === k);
  return `<header class="sh"><h1 tabindex="-1">${MAPS[st.map].name}</h1>${buyTabs()}<p>${plural(mine.length, 'lineup')} pros repeat in ${BUYIN[st.buy]}, most thrown first.</p></header>
  <div class="find"><input id="q" type="search" placeholder="Find a place or grenade" aria-label="Find a place or grenade" value="${esc(st.q)}" autocomplete="off" spellcheck="false"><kbd aria-hidden="true">/</kbd><button class="wipe" data-wipe aria-label="Clear the search"></button></div>
  ${typeBar(any)}${mine.some(l => l.spawn) ? `<button class="tick" data-spawn aria-pressed="${!!st.spawn}">Throws from your spawn</button>` : ''}${mine.some(l => l.blocks) ? `<button class="tick" data-block aria-pressed="${st.block}">Only molotovs that stop smokes ${icon('block')}</button>` : ''}
  ${st.spawn ? spawnHTML(mine) : ''}<div id="found">${foundHTML()}</div>`;
}
// A close-up of spawn to tap the spot you started on: nobody knows their spawn by number. A tap picks the nearest spot, so crowded spawns work with a thumb
const spawnsOf = () => M().spawns?.[st.side] || [];
function spawnBox() {
  const o = M().ov, P = spawnsOf().map(p => [(p[0] - o.x) / o.s, (o.y - p[1]) / o.s]), xs = P.map(p => p[0]), ys = P.map(p => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
  const pad = 210 / o.s, w = Math.max(x1 - x0 + 2 * pad, (y1 - y0 + 2 * pad) * 1.5), h = w / 1.5; return {P, x:(x0 + x1 - w) / 2, y:(y0 + y1 - h) / 2, w, h};
}
function spawnHTML(mine) {
  if (!spawnsOf().length) return '';
  const {P, x, y, w, h} = spawnBox(), o = M().ov, has = new Set(mine.map(l => l.spawn)), r = Math.min(w / 46, ...P.flatMap((p, i) => P.slice(0, i).map(q => Math.hypot(p[0] - q[0], p[1] - q[1]) * .36))), low = o.low != null && spawnsOf().every(p => p[2] < o.low);
  return `<div class="spawns"><p id="spawnsay">${st.spawn === true ? 'Tap the spot you spawned on. Each mark points the way you face, and the bright ones have throws.' : has.has(st.spawn) ? 'Your spawn. Tap another spot to change it.' : `Pros don’t repeat a throw from this spawn${st.buy === 'full' ? '' : ' in ' + BUYIN[st.buy]}.`}</p>
  <svg viewBox="${[x, y, w, h].map(v => v.toFixed(1)).join(' ')}" role="group" aria-labelledby="spawnsay"><image href="assets/${st.map}-${low ? 'lower' : 'radar'}.png" width="1024" height="1024"/>${P.map(([a, b], i) => `<g class="sp ${has.has(i + 1) ? 'has' : ''} ${st.spawn === i + 1 ? 'on' : ''}" data-sp="${i + 1}" tabindex="0" role="button" aria-pressed="${st.spawn === i + 1}" aria-label="Spawn ${i + 1}${has.has(i + 1) ? '' : ', no throws'}" transform="translate(${a.toFixed(1)} ${b.toFixed(1)})"><path transform="rotate(${-(spawnsOf()[i][3] || 0)}) scale(${r.toFixed(2)})" d="M1.95 0L.62 .8A1 1 0 1 1 .62 -.8Z"/></g>`).join('')}</svg></div>`;
}
function foundHTML() {
  if (st.spawn && spawnsOf().length && !st.q && (st.spawn === true || !find(st.map, st.side).length)) return '';
  const gs = places();
  if (!gs.length) { const e = elsewhere();
    return `<p class="none">${e.length ? `Not on the ${SIDES[st.side]} side of ${MAPS[st.map].name}${st.buy === 'full' ? '' : ' in ' + BUYIN[st.buy]}, but it is here:` : 'Nothing matches. Check the spelling or try another grenade.'}</p>${e.length ? `<ul class="else">${e.map(x => `<li><button data-jump="${x.m}/${x.s}/${x.b}"><b>${MAPS[x.m].name}, ${SIDES[x.s]} side${x.b === st.buy ? '' : ', ' + BUYIN[x.b]}</b><span>${plural(x.n, 'lineup')}</span></button></li>`).join('')}</ul>` : ''}<button class="btn" data-clear>Clear the search</button>`; }
  const few = st.q || st.type !== 'all' || st.spawn || st.block ? 6 : 3;
  return gs.map(g => groupHTML(g, few)).join('');
}
function groupHTML(g, max) {
  const more = g.ls.length - max;
  return `<section class="group" data-g="${g.key}" style="--tall:${39.5 + 77 * (more > 0 ? max : g.ls.length) + (more > 0 ? 40 : 0)}px"><h2><button data-place="${g.key}">${esc(g.name)}</button><span>${g.ls.length}</span></h2>
  <ul>${g.ls.slice(0, more > 0 ? max : 999).map(l => row(l, 'From ' + low1(l.from), used(l))).join('')}</ul>${more > 0 ? `<button class="more" data-place="${g.key}">${more} more to ${esc(g.name)}</button>` : ''}</section>`;
}
function placeHTML(g) {
  const all = lineups().filter(l => l.side === st.side && slug(l.place) === g.key), has = k => all.some(l => l.type === k), cut = words(st.q).length || st.spawn || st.block;
  return `<nav class="step"><button class="back" data-place="">All of ${MAPS[st.map].name}</button></nav>
  <header class="sh"><h1 tabindex="-1">${esc(g.name)}</h1>${buyTabs(b => inBuy(b, () => lineups().some(l => l.side === st.side && slug(l.place) === g.key)), 'No lineup here is thrown often enough on this buy')}<p>${plural(g.ls.length, 'lineup')} from the ${SIDES[st.side]} side in ${BUYIN[st.buy]}${g.ls.length > 1 ? ', most thrown first' : ''}.</p></header>
  ${Object.keys(TYPES).filter(has).length > 1 ? typeBar(has) : ''}${cut && g.ls.length < all.length ? `<button class="more" data-all>Your search is still on. Show all ${all.length}</button>` : ''}
  <ul class="rows">${g.ls.map(l => row(l, 'From ' + low1(l.from), used(l))).join('')}</ul>`;
}
// "Top mid" reads "top mid" inside a sentence; "T spawn", "CT", "A ramp" keep their capitals
const low = s => /^[A-Z]([A-Z\d]|\s|$)/.test(s) ? s : s[0].toLowerCase() + s.slice(1), low1 = s => esc(low(s));

// what counts as each buy, in a sentence
const ABOUT = {
  half:'A half buy is a team with $2,000 to $4,000 of kit per player: SMGs, Galils, FAMAS, a mix of rifles and pistols, or only pistols and armour.',
  eco:'An eco is a team with under $2,000 of kit per player against one that has guns. Players holding a saved rifle or AWP are left out.',
  pistol:'The first round of each half. There are only two a game, so these numbers rest on fewer rounds.'};
const GUNS = {rifle:'rifle', awp:'AWP', 'cheap rifle':'Galil, FAMAS or Scout', smg:'SMG', shotgun:'shotgun', lmg:'machine gun', pistol:'pistol only'};
// guns worth a word: not the rifle everyone has on a full buy, nor the pistol everyone has on a pistol round
const guns = p => (p.guns || []).filter(g => g[1] >= .1).slice(0, 3);
const cell = (v, what) => `<span class="v">${v}<span class="vh"> ${what}</span></span>`, CELLS = {Used:(q, share, of) => cell(pct(share), `of ${of} used`), Won:q => cell(pct(q.win), 'won'), Kills:q => cell(perRound(q).toFixed(2), 'kills per round')};
// two columns, and the one the list is ordered by comes first
const COLUMNS = {used:['Used', 'Won'], won:['Won', 'Used'], kills:['Kills', 'Used'], setup:['Used', 'Won']}, cells = (q, share, of = 'rounds') => COLUMNS[order()].map(k => CELLS[k](q, share, of)).join('');
function positionsHTML() {
  const s = S(), least = Math.min(...s.pos.map(p => p.n), ...held().map(h => h.of)), by = order(), kills = by === 'kills', setup = by === 'setup', no = ranking(), name = i => `${no.indexOf(i) + 1} ${low1(s.pos[i].name.split(',')[0])}`;
  if (!s.pos.length) return `<header class="sh"><h1 tabindex="-1">${MAPS[st.map].name}</h1>${buyTabs()}<p>Too few ${BUYIN[st.buy]} on ${MAPS[st.map].name} have full recordings to say where pros stand on the ${SIDES[st.side]} side. ${lineups().some(l => l.side === st.side) ? 'The lineups come from more games, so those are there.' : ''}</p></header>`;
  return `<header class="sh"><h1 tabindex="-1">${MAPS[st.map].name}</h1>${buyTabs()}<p>${FULL ? 'Spots pros hold, or meet the first enemy from,' : 'Where pros stand 20 seconds into a round'} on the ${SIDES[st.side]} side in ${BUYIN[st.buy]}. ${setup ? 'How often CTs are at each early in the round.' : kills ? 'Most kills per round first, counted from the first enemy on. Small gaps are often luck, so take this order as a hint.' : by === 'won' ? 'Most rounds won first. Most gaps are small enough to be luck, so take this order as a hint.' : st.side === 't' ? 'Most used first, and that is often where Ts wait before they attack.' : 'Most used first.'}</p></header>
  <div class="types by" role="group" aria-label="Order positions by">${Object.entries({used:'Most used', won:'Rounds won', kills:'Kills', ...(planned() && {setup:'Setup'})}).map(([k, n]) => `<button data-by="${k}" aria-pressed="${by === k}">${n}</button>`).join('')}</div>
  ${key()}
  ${five() ? `<div class="types by" role="group" aria-label="Player colours">${Object.entries({on:'Player colours', off:'No colours'}).map(([k, n]) => `<button data-paint="${k}" aria-pressed="${paint === k}">${n}</button>`).join('')}</div>${paint === 'off' ? '' : `<ul class="five">${five()}</ul><p class="fine">One colour is one of the five CTs: the spots they move between, or pick from round to round. Two colours on a spot means two players share it, and grey is the time others play it.</p>`}` : ''}
  ${setup ? setupHTML() : `<p class="heads" aria-hidden="true">${COLUMNS[by].map(t => `<span>${t}</span>`).join('')}</p>
  <ol class="ranks">${ranking().map((i, k) => { const p = s.pos[i]; return `<li><button class="rank" data-p="${i}"><span class="n">${k + 1}</span><b>${esc(p.name)}</b>${cells(p, p.used)}<span class="role">${esc(p.role)}${either(p).length ? ` <em>When held, usually here or ${either(p).map(name).join(' or ')}, ${rarely(p)}.</em>` : ''}${crowdLine(p)}</span></button></li>`; }).join('')}</ol>`}
  <p class="fine">${SIDES[st.side]} sides win ${pct(s.base)} of these ${FULL && s.rounds ? num(s.rounds) + ' ' : ''}rounds.${setup ? '' : ' Used is how often someone stays at the spot for three seconds or more' + (st.side === 'ct' ? ' in the first 40 seconds' : ' before the plant') + '.' + (kills ? '' : ' Won counts the rounds where the first enemy is met from there; for the dots below, every round they are held.')}</p>${ABOUT[st.buy] ? `<p class="fine">${ABOUT[st.buy]}${least < 40 ? ` Spots here rest on as few as ${least} rounds, so take the order, the win rates and the clock times as a hint.` : ''}</p>` : ''}
  ${heldHTML()}`;
}
// quieter dots for spots without a number: held early or later by CTs, and by Ts after the plant. The list names them, and each opens with its own numbers
const HELD = {ct:{early:['Also held early', 'Spots CTs hold in the first 40 seconds, where the first enemy rarely shows up.'], late:['Later in the round', 'Where CTs go and hold after 40 seconds, before the bomb is planted. Counts only rounds that get that far.']}, t:{wait:['Before the plant', 'Where Ts wait for three seconds or more, often without an enemy in view.'], A:['After planting A', 'Where Ts hold once the bomb is down. Counts every plant on A, also when the CTs save.'], B:['After planting B', 'Where Ts hold once the bomb is down. Counts every plant on B, also when the CTs save.']}};
// the same for one of them: what it is, the rounds it counts, and what its bars compare with
const HELD1 = {early:['CTs hold this spot in the first 40 seconds. The first enemy rarely shows up here.', 'of all rounds'], late:['CTs go here and hold after 40 seconds, before the bomb is planted.', 'of rounds still open at 46 seconds'], wait:['Ts wait here before the plant, often without an enemy in view.', 'of all rounds'], A:['Ts hold this spot after planting A.', 'of rounds with a plant on A'], B:['Ts hold this spot after planting B.', 'of rounds with a plant on B']};
const held = () => S()?.holds || [], holdKey = h => `h-${h.when}-${h.x}_${h.y}`;
// the same spot on another buy, or after a recount moved it a little
const sameHold = (h, buy, side = M().sides[st.side]) => { const far = side.on[buy].holds?.map((o, i) => [Math.hypot(o.x - h.x, o.y - h.y, h.z == null ? 0 : o.z - h.z), i]).filter(([d, i]) => d < 150 && side.on[buy].holds[i].when === h.when) || []; return far.length ? far.sort((a, b) => a[0] - b[0])[0][1] : -1; };
// in the order of the list
const heldIn = w => held().map((h, i) => [h, i]).filter(([h]) => h.when === w).sort(([a], [b]) => order() === 'kills' ? perRound(b) - perRound(a) : order() === 'won' ? lift(b, b.base) - lift(a, a.base) : heldShare(b) - heldShare(a)), heldOrder = () => Object.keys(HELD[st.side]).flatMap(w => heldIn(w).map(([, i]) => i));
const FIRM = w => w === 'early' || w === 'wait'; // the rest come later in a round, and are drawn fainter
const heldShare = h => st.side === 't' ? h.share : h.when === 'early' ? h.early : h.late;
const upWords = up => up.map(k => k === 'smoke' ? 'smoke' : 'fire').join(' and '); // what is usually burning or smoking in view, so the pictures have it too
// what players on a dot usually look at, and the other angle where they are split
function holdShot(i) {
  const h = held()[i], vs = h?.views || [], fs = vs.map((_, k) => file(`hold-${h.pic || `${st.side}-${h.when}-${h.x}_${h.y}`}-view${k ? k + 1 : ''}`)), caps = vs.map((_, k) => k ? 'The other usual view' : 'The usual view');
  return vs.map((v, k) => { const o = [k, ...fs.keys()].filter((x, n, a) => a.indexOf(x) === n); return `<button class="shot big sight" data-pic="${o.map(x => fs[x]).join('|')}" data-cap="${o.map(x => caps[x]).join('|')}" aria-label="Enlarge ${low1(caps[k])} from ${esc(h.name)}"><img loading="lazy" src="${fs[k]}" alt="${caps[k]} from ${esc(h.name)}"></button><p class="cap">${caps[k]}, ${pct(v.share)} of the time${v.smoke ? '. A smoke is nearly always up here' : ''}</p>`; }).join('');
}
function heldHTML() {
  const of = w => w === 'A' || w === 'B' ? 'plants' : 'rounds', heads = COLUMNS[order()].map(t => `<span aria-hidden="true">${t}</span>`).join('');
  return Object.entries(HELD[st.side]).map(([w, [title, text]]) => { const hs = heldIn(w); return hs.length ? `<section class="held"><h2><i class="k-dot ${FIRM(w) ? '' : 'soft'}"></i>${title}${heads}</h2><p class="cap">${text}</p><ul>${hs.map(([h, i]) => `<li><button data-hold="${i}"><b>${esc(h.name)}${w === 'wait' && crowd(h) ? `<small>${crowd(h)[1]}, ${pct(crowd(h)[2])}</small>` : ''}</b>${cells(h, heldShare(h), of(w))}</button></li>`).join('')}</ul></section>` : ''; }).join('');
}
// what the marks on the map mean
// the spots that are one CT's, by colour. A spot two players share shows both, each as large as its share
// who plays where: each of the five CTs has a colour, and a spot shows every one who plays at least about a quarter of it
let paint = 'on';
const roles = () => st.side === 'ct' && S().roles || null;
const painted = p => { if (st.side === 't') return {alone:[[3, 1]], pair:[[1, 1]]}[crowd(p)?.[0]]; const r = paint !== 'off' && roles()?.[p.c], rest = r && 1 - r.reduce((a, [, s]) => a + s, 0); return r ? rest >= .08 ? [...r, [-1, rest]] : r : undefined; }; // -1: everyone else
const five = () => roles() && [0, 1, 2, 3, 4].map(j => { const mine = ranking().map((i, k) => [k + 1, S().pos[i]]).map(([n, p]) => [n, p, roles()[p.c]?.find(r => r[0] === j)?.[1] || 0]).filter(x => x[2]).sort((a, b) => b[2] - a[2]); return `<li><i style="border-color:var(--p${j})"></i><span>${mine.map(([n, p, r]) => `${roles()[S().pos[ranking()[n - 1]].c][0][0] === j ? `<b>${n} ${esc(p.name.split(',')[0])}</b>` : `${n} ${esc(p.name.split(',')[0])}`}`).join(', ')}</span></li>`; }).join('');
// a spot often held with an AWP has the rifle at its lower right. It is the silhouette of the game's own icon, redrawn for 13 to 18 px: a shorter and thicker barrel and more air under the scope, or those would be thinner than a pixel
const AWP = '<svg class="awp" viewBox="0 0 88 28" aria-hidden="true"><path d="M0 13L5.5 11.4H16L17.5 13.2H26L27.5 10.6H65V9.6H87L88 12.2L87 15H65V20H48L43 19.4V23.4H34V20.6H28.5L27 26H18.5L15 22.4H10L9 26.4H0ZM24 3.4L31 3H45L54 1.8V8L44 7.4V11H32.5V7.4L24 7.8Z"/><path class="hole" d="M18.9 18.4a3 2.5 0 1 0 6 0a3 2.5 0 1 0-6 0Z"/></svg>', awped = p => !!p.awp && st.buy === 'full', awpKey = () => S().pos.some(awped) ? `<li>${AWP}Often held with an AWP${st.side === 'ct' && !flat && roles() && paint !== 'off' ? ', in the colour of who has it' : ''}</li>` : '';
const key = () => st.side === 'ct' ? `<ul class="key">${S().pos.some(p => p.either.length) ? '<li><i class="k-join"></i>Usually one or the other</li>' : ''}${tiesDrawn().length ? '<li><i class="k-join soft"></i>Sometimes goes there to help</li>' : ''}${awpKey()}${held().length ? '<li><i class="k-dot"></i>Also held, faint when later</li>' : ''}</ul>`
  : ties().length || held().length || S().pos.some(crowd) || awpKey() ? `<ul class="key">${[['alone', 3, 'Often alone'], ['pair', 1, 'Often with one teammate']].map(([k, j, t]) => S().pos.some(p => crowd(p)?.[0] === k) ? `<li><i class="k-ring" style="border-color:var(--p${j})"></i>${t}</li>` : '').join('')}${ties().length ? '<li><i class="k-join soft"></i>Most often played at the same time</li>' : ''}${awpKey()}${held().length ? '<li><i class="k-dot"></i>Also held, faint after the plant</li>' : ''}</ul>` : '';
function setupHTML() {
  const ps = S().pos;
  return `<p class="heads one" aria-hidden="true"><span>Covered</span></p><ol class="jobs">${jobs().map(g => { const held = ps[g[0]].held; return `<li><div>${g.map(i => `<button class="rank" data-p="${i}"><span class="n">${i + 1}</span><b>${esc(ps[i].name)}</b></button>`).join('<span class="or">or</span>')}${ps[g[0]].two >= DOUBLE ? '<span class="or two">Often two players</span>' : ''}</div><span class="v">${pct(held)}<span class="vh"> of the time</span></span></li>`; }).join('')}</ol>
  <p class="fine">Covered is how often a CT is at the spot, or at one of the spots in the row, 15 to 30 seconds into the round while all five are alive. One player can cover two rows when the spots are close together.</p>`;
}
// the same for one position, in words
function withHTML(p) {
  const link = (i, name) => `<button class="link" data-p="${i}">${esc(name)}</button>`, e = either(p).map(i => link(i, S().pos[i].name.split(',')[0])).join(' or '), t = tied(st.pos).map(([i, r]) => `${link(i, S().pos[i].name)} (${st.side === 'ct' ? `in ${pct(r)} of the rounds someone plays here` : `${pct(r)} of rounds`})`).join(' or ');
  return (p.held != null ? `<p class="why">${e ? `When it is held, usually here or ${e}, ${rarely(p)}. ` : ''}A CT is ${e ? 'at one of them' : 'here'} ${pct(p.held)} of the time 15 to 30 seconds into the round${p.two >= DOUBLE ? ', often two' : ''}.</p>` : p.mates ? `<p class="why">${pack(p, 'When the first enemy appears')}</p>` : '')
    + (t ? `<p class="why">${st.side === 'ct' ? 'When Ts build up elsewhere, players here sometimes go to help at ' : 'Often played at the same time as '}${t}.</p>` : '');
}
// Where a number sits between the lowest and the highest of its kind, with the typical one in the middle. The bar fills from there, so a full half means none is further out on that side.
// Each half has its own scale. Gaps inside the 95% margin may be luck, so they stay faint
function versus(of, t, error, [up, down, tone], typical, among, me, show) {
  const gap = of(me) - t, all = among.map(of), low = Math.min(...all), high = Math.max(...all), room = gap > 0 ? high - t : t - low, sure = Math.abs(gap) >= 1.96 * error;
  const say = `${sure ? `${gap > 0 ? up : down} than` : 'close to'} typical, ${typical}${show ? `. Lowest ${show(low)}, highest ${show(high)}` : ''}`;
  return `<i class="vs ${gap > 0 ? 'up' : 'down'} ${!sure ? 'luck' : tone ? gap > 0 ? 'good' : 'bad' : ''}" style="--w:${(room > 0 ? Math.min(1, Math.abs(gap) / room) * 50 : 0).toFixed(1)}%" role="img" aria-label="${cap(say)}" title="${cap(say)}"></i>`;
}
const BETTER = ['better', 'worse', true], MORE = ['more', 'less'], CLOCK = ['earlier', 'later']; // the clock counts down, so a higher time is earlier
const span = (a, b) => `${clock(a)}–${clock(b)}`, margin = (t, n) => Math.sqrt(t * (1 - t) / n); // the margin of a share comes from the typical one: at 0% or 100% here it would be nothing
const medianError = (t25, t75, n) => (t75 - t25) / 1.35 * 1.25 / Math.sqrt(n);
const TYP = '<p class="typ" aria-hidden="true"><span><i>lowest</i><i>typical</i><i>highest</i></span></p>', fact = (name, value, bar = '') => `<div><dt>${name}</dt><dd>${bar}<span>${value}</span></dd></div>`;
// the typical position is the average of the numbered ones on the same side and buy, with kills, deaths and fights pooled so busy spots count for more
const WITH = {rifle:'a rifle', awp:'an AWP', 'cheap rifle':'a Galil, FAMAS or Scout', smg:'an SMG', shotgun:'a shotgun', lmg:'a machine gun', pistol:'only a pistol'};
const wonFight = q => q.fk ?? q.ok, fights = q => wonFight(q) + (q.fd ?? q.od), diedAt = q => q.kd ? q.kills / q.kd : 0, withGun = g => q => (q.guns || []).find(x => x[0] === g)?.[1] ?? .025; // guns under 5% are not in the data, so they count as half of that
function factsHTML(p) {
  const ps = S().pos, sum = (f, o = ps) => o.reduce((a, q) => a + f(q), 0), each = f => sum(q => f(q) * q.n_player) / sum(q => q.n_player), two = v => v.toFixed(2);
  const won = wonFight, duels = fights, deaths = diedAt, met = q => -(q.t25 + q.t75) / 2, gun = withGun;
  const bar = (of, t, error, words, show, among = ps) => versus(of, t, error, words, show(t), among, p, show), part = v => v === .025 ? 'under 5%' : pct(v);
  const surv = each(q => q.surv), duel = sum(won) / sum(duels), kpr = sum(q => q.kills) / sum(q => q.n_player), kd = sum(q => q.kills) / sum(deaths), pick = sum(q => q.pick) / ps.length, used = sum(q => q.used) / ps.length, rate = q => won(q) / duels(q);
  // in the order that matters for winning: the round, what to bring, the fights, then staying alive. The rest is background
  return `${TYP}<dl class="facts stats">${fact('Rounds won', `${pct(p.win)} <small>${pm(p.ci)}</small>`, bar(q => q.win, S().base, p.ci / 1.96, BETTER, pct))}${st.buy === 'pistol' ? '' : guns(p).map(([g, v]) => { const t = each(gun(g)); return fact(`With ${WITH[g]}`, pct(v), bar(gun(g), t, margin(t, p.n_player), MORE, part)); }).join('')}${duels(p) >= 20 ? fact(FULL ? 'Win the first fight' : 'Win the opening duel', pct(rate(p)), bar(rate, duel, margin(duel, duels(p)), BETTER, pct, ps.filter(q => duels(q) >= 20))) : ''}${fact('Kills per round', two(perRound(p)), bar(perRound, kpr, Math.sqrt(kpr / p.n_player), BETTER, two))}${fact('Kills per death', two(p.kd), bar(q => q.kd, kd, p.kills && p.kd ? p.kd * Math.sqrt(1 / p.kills + 1 / deaths(p)) : Infinity, BETTER, two))}${fact('Survive the round', pct(p.surv), bar(q => q.surv, surv, margin(surv, p.n_player), BETTER, pct))}${p.sees ? fact('Clock at first enemy', span(p.t25, p.t75), versus(met, each(met), medianError(p.t25, p.t75, p.n), CLOCK, span(each(q => q.t25), each(q => q.t75)), ps, p)) : ''}${fact('Rounds used in', pct(p.used), bar(q => q.used, used, margin(used, p.n / p.pick), MORE, pct))}${fact('First enemy met here', pct(p.pick), bar(q => q.pick, pick, margin(pick, p.n / p.pick), MORE, pct))}${fact('Rounds in the sample', num(p.n))}</dl>`;
}
const throwsA = (p, k) => p.lineups.some(q => LU(q.id).type === k);
function positionHTML() {
  const p = P(), id = p.pic || `pos-${st.side}-${p.c}`, o = ranking(), next = d => o[(o.indexOf(st.pos) + d + o.length) % o.length];
  if (st.type !== 'all' && !throwsA(p, st.type)) st.type = 'all';
  return `<nav class="step"><button class="back" data-pos="">All positions</button><span><button data-p="${next(-1)}" aria-label="Previous position">Previous</button><button data-p="${next(1)}" aria-label="Next position">Next</button></span></nav>
  <header class="sh"><h1 tabindex="-1">${esc(p.name)}</h1><p>${esc(p.role)}</p><p class="lead"><b>${pct(p.win)}</b> ${pm(p.ci)} of rounds won from here. The ${SIDES[st.side]} side average is ${pct(S().base)}.${p.n < 40 ? ` That is from only ${num(p.n)} rounds, so take it as a hint.` : ''}</p>${withHTML(p)}${buyTabs(b => M().sides[st.side].on[b].pos.some(q => q.c === p.c))}</header>
  ${p.pics === false ? '<p class="cap">There is no picture of this spot yet. The map shows where it is and which way to look.</p>' : `<button class="shot big sight" data-pic="${file(id + '-view')}|${file(id + '-stand')}" data-cap="Your view|Where to stand" aria-label="Enlarge the view from ${esc(p.name)}">${p.clip ? `<video muted loop playsinline autoplay poster="${file(id + '-view')}" src="${clip(id + '-view')}"></video>` : `<img src="${file(id + '-view')}" alt="View from ${esc(p.name)}">`}</button>
  <p class="cap">${FULL ? 'Your view as the first enemy appears' + (p.up ? `, with the ${upWords(p.up)} usually there` : '') : p.yaw == null ? 'The view from here' : 'Facing where most kills from here happen'}</p>
  <button class="shot big" data-pic="${file(id + '-stand')}|${file(id + '-view')}" data-cap="Where to stand|Your view" aria-label="Enlarge where to stand"><img src="${file(id + '-stand')}" alt="Where to stand at ${esc(p.name)}"></button>
  <p class="cap">The most common spot</p>`}
  ${factsHTML(p)}
  ${throwsHTML(p)}`;
}
function throwsHTML(p) {
  return `<section class="group"><h2>What they throw<span>${p.lineups.length}</span></h2>${p.lineups.length ? '<p class="cap">The most common grenades of players who hold this spot, at any time in the round.</p>' + typeBar(k => throwsA(p, k)) + `<ul>${shown().map(l => { const q = p.lineups.find(x => x.id === l.id); return row(l, l.place, `From ${low1(l.from)}, in ${pct(q.share)} of rounds`); }).join('')}</ul>` : '<p class="none">Too few repeated throws from here to recommend one.</p>'}</section>`;
}
// One of the quiet dots. It has no first enemy to count from, so its numbers start when a player settles there
function holdHTML() {
  const h = P(), o = heldOrder(), next = d => o[(o.indexOf(st.hold) + d + o.length) % o.length], [text, of] = HELD1[h.when], few = h.of < 40 ? ` That is from only ${num(h.of)} rounds, so take it as a hint.` : '';
  if (st.type !== 'all' && !throwsA(h, st.type)) st.type = 'all';
  return `<nav class="step"><button class="back" data-pos="">All positions</button>${o.length > 1 ? `<span><button data-hold="${next(-1)}" aria-label="Previous spot">Previous</button><button data-hold="${next(1)}" aria-label="Next spot">Next</button></span>` : ''}</nav>
  <header class="sh"><h1 tabindex="-1">${esc(h.name)}</h1><p>${text}</p><p class="lead"><b>${pct(h.win)}</b> ${pm(h.ci)} of rounds won from here. ${FIRM(h.when) ? `The ${SIDES[st.side]} side wins ${pct(h.base)} ${of}.` : `Someone has to be alive to hold it, so this is usually higher than the ${pct(h.base)} ${SIDES[st.side]}s win ${of}.`}${few}</p>${buyTabs(b => sameHold(h, b) >= 0)}</header>
  ${holdShot(st.hold) || '<p class="cap">There is no picture of this spot yet. The map shows where it is.</p>'}
  ${h.mates ? `<p class="why">${pack(h, 'After waiting here for three seconds')}</p>` : ''}
  ${holdFacts(h)}
  ${throwsHTML(h)}`;
}
function holdFacts(h) {
  // a dot counts from the moment a player settles and a numbered position from the first enemy, so a dot only compares with dots held in the same part of the round
  const ps = held().filter(q => q.when === h.when), bars = ps.length >= 3, sum = f => ps.reduce((a, q) => a + f(q), 0), each = f => sum(q => f(q) * q.n_player) / sum(q => q.n_player), two = v => v.toFixed(2);
  const bar = (of, t, error, words, show) => bars ? versus(of, t, error, words, show(t), ps, h, show) : '', part = v => v === .025 ? 'under 5%' : pct(v), n = h.n_player;
  const surv = each(q => q.surv), kpr = sum(q => q.kills) / sum(q => q.n_player), kd = sum(q => q.kills) / sum(diedAt), after = h.when === 'A' || h.when === 'B';
  return `${bars ? TYP : ''}<dl class="facts stats">${fact('Rounds won', `${pct(h.win)} <small>${pm(h.ci)}</small>`, bar(q => q.win, each(q => q.win), h.ci / 1.96, BETTER, pct))}${st.buy === 'pistol' ? '' : guns(h).map(([g, v]) => { const t = each(withGun(g)); return fact(`With ${WITH[g]}`, pct(v), bar(withGun(g), t, margin(t, n), MORE, part)); }).join('')}${fights(h) >= 20 ? fact('Win the fights here', pct(wonFight(h) / fights(h))) : ''}${fact('Kills per round', two(perRound(h)), bar(perRound, kpr, Math.sqrt(kpr / n), BETTER, two))}${fact('Kills per death', two(h.kd), bar(q => q.kd, kd, h.kills && h.kd ? h.kd * Math.sqrt(1 / h.kills + 1 / diedAt(h)) : Infinity, BETTER, two))}${fact('Survive the round', pct(h.surv), bar(q => q.surv, surv, margin(surv, n), BETTER, pct))}${after ? fact('Seconds after the plant', `${Math.round(h.t25)}–${Math.round(h.t75)}`) : fact('Clock when they settle', span(h.t25, h.t75))}${fact(after ? 'Plants used in' : 'Rounds used in', pct(heldShare(h)))}${fact('Rounds in the sample', num(h.of))}</dl>
  <p class="cap">Kills and survival count from the moment a player settles here.${bars ? ` The bars compare this spot with the others ${{early:'held early', late:'held later in the round', wait:'held before the plant'}[h.when] || `held after planting ${h.when}`}.` : ''}</p>`;
}

const LOCAL = location.protocol === 'http:' && location.hostname === 'localhost' && !!window.SPOTS;
const PLAY_NOTE = 'Starts CS2 if it is closed, loads the map and puts you on the spot with the grenade.';
// the typical lineup is one of the same kind, on the same map, side and buy. How often and by how many are compared by ratio with the middle one, because a few are thrown ten times as much as the rest
function lineupFacts(l, q) {
  const kin = lineups().filter(x => x.side === l.side && x.type === l.type), enough = kin.length > 3, n = count(l), ql = quality(l);
  const bar = (of, t, error, words, typical, among = kin, show) => enough ? versus(of, t, error, words, typical, among, l, show) : '';
  const middle = f => { const v = kin.map(f).sort((a, b) => a - b), h = v.length >> 1; return v.length % 2 ? v[h] : (v[h - 1] + v[h]) / 2; }, times = (f, typical) => { if (!enough || !f(l)) return ''; const t = middle(f); return bar(x => Math.log(f(x)), Math.log(t), 1 / Math.sqrt(f(l)), MORE, typical(Math.round(t)), kin, v => num(Math.round(Math.exp(v)))); };
  const timed = kin.filter(x => x.t25 != null), early = timed.reduce((a, x) => a + x.t25, 0) / timed.length, late = timed.reduce((a, x) => a + x.t75, 0) / timed.length;
  const thrown = l.buy ? [st.buy, ...Object.keys(BUYS).filter(b => b !== st.buy)].filter(b => l.buy[b]).map(b => `${num(l.buy[b][0])} ${l.buy[b][0] === 1 ? BUYS[b].toLowerCase() : BUYIN[b]}`).reduce((all, x) => !all ? x : `${all}<span class="rest"><span class="more">, </span><span class="also">${x}</span></span>`, '') || plural(l.uses, 'round') : plural(l.uses, 'round');
  return `${enough ? TYP : ''}<dl class="facts stats">${q?.uses ? fact(`Used by players at ${esc(P().name)}`, pct(q.share)) : ''}${FULL ? '' : fact('This spot and aim', `${plural(l.repeat, 'throw')} by ${l.players} pros`) + fact('Consistency', ql)}${FULL && n >= 20 ? fact(`Won when thrown${st.buy === 'full' ? '' : ' in ' + BUYIN[st.buy]}`, `${pct(used3(l)[1])} <small>${pm(used3(l)[2])}</small>`) : ''}${l.t25 == null ? '' : fact('Clock at throw', span(l.t25, l.t75), bar(x => -(x.t25 + x.t75) / 2, -(early + late) / 2, medianError(l.t25, l.t75, l.uses || l.repeat), CLOCK, span(early, late), timed))}${FULL ? fact('Same spot and aim', `${l.players} pros<span class="more">, </span><span class="also">${num(l.repeat)} exact throws</span>`, times(x => x.players, t => `${t} pros`)) + fact('Consistency', ql) : ''}${FULL && l.uses ? fact('Thrown in', thrown, times(count, t => `${num(t)} ${BUYIN[st.buy]}`)) : ''}</dl>`;
}
function lineupHTML(l) {
  const list = shown().map(x => x.id), at = list.indexOf(l.id), go = d => list[(at + d + list.length) % list.length], x = pics(l), ql = quality(l), kind = l.type === 'he' ? 'HE' : TYPES[l.type].toLowerCase();
  const doors = {shut:'Any door on the way has to be closed, and the glass unbroken.', open:'Doors on the way have to be open, and any glass broken.', away:'The door has to be open, swung away from you, and any glass on the way broken.', toward:'The door has to be open, swung toward you, and any glass on the way broken.', gone:'The door or glass on the way has to be broken first.'}[l.doors];
  const move = l.move === 'stand' ? (l.ladder ? 'Get on the ladder here and hold still.' : l.crouch ? (l.jump ? 'Crouch first, and keep holding it as you jump and throw.' : 'Hold crouch the whole time.') : l.air ? `Stand still, then hold ${l.dir} as you jump.` : 'Stand still before you throw.') : l.runup ? `Start here, then ${l.move} ${l.dir || 'forward'} as you throw.` : `The grenade leaves your hand here, so start a few steps back and ${l.move} ${l.dir || 'forward'} through this spot.`;
  const views = [['stand', 'Stand', x.stand], ['ground', 'Straight down', x.ground], ['aim', 'Aim', x.aim], ['zoom', 'Up close', x.zoom], ['clip', 'Throw', l.clip && clip(l.id)]].filter(v => v[2]); // every picture opens the same large view, on its own tab
  const open = k => `data-pic="${views.map(v => v[2]).join('|')}" data-cap="${views.map(v => v[1]).join('|')}" data-at="${views.findIndex(v => v[0] === k)}"`;
  const say = (title, text, more = '') => `<p class="say"><b>${esc(String(title).replace(/\.$/, ''))}.</b> <span>${text}</span>${more}</p>`;
  const q = st.view === 'positions' ? P()?.lineups.find(o => o.id === l.id) : null;
  return `<header class="lh"><nav class="step"><button class="back" data-close><span>${st.view === 'positions' ? esc(P().name) : st.place ? esc(l.place) : 'All of ' + MAPS[st.map].name}</span></button>${list.length > 1 && at >= 0 ? `<span class="turn"><button data-l="${go(-1)}" aria-label="Previous lineup">Previous</button><button data-l="${go(1)}" aria-label="Next lineup">Next</button></span>` : ''}</nav>
  <div class="what"><h1 tabindex="-1">${esc(l.place)} ${kind}</h1><p>From ${low1(l.from)}</p></div></header>
  <ol class="steps" aria-label="How to throw it">
  <li class="s-stand"><div class="pic">${x.stand ? `<button class="shot big" ${open('stand')} aria-label="Enlarge where to stand"><img src="${x.stand}" alt="A player standing where this ${kind} is thrown from"></button>` : ''}${x.ground ? `<button class="shot inset" ${open('ground')} aria-label="Enlarge: looking straight down from the spot" title="Look straight down and match the ground"><img src="${x.ground}" alt="The ground at your feet when you look straight down"></button>` : ''}</div>${say(l.where || (l.spawn ? 'Spawn on this spot' : 'Stand at ' + low(l.from)), move)}</li>
  <li class="s-aim"><div class="pic"><button class="shot big aim" ${open('aim')} aria-label="Enlarge the aim picture"><img src="${x.aim}" alt="What you see when you aim this lineup"></button>${sightHTML()}</div>${say(l.aim || 'Put your crosshair on the mark', `Pitch ${l.pitch.toFixed(1)}, yaw ${l.yaw.toFixed(1)}.`)}</li>
  <li class="s-throw"><div class="pic">${l.clip ? `<button class="shot big" ${open('clip')} aria-label="Enlarge the clip of the throw"><video autoplay muted loop playsinline poster="${x.aim}" src="${clip(l.id)}"></video></button>` : `<div class="shot big noclip"><span>${l.unsure ? 'No clip: this one missed when it was tested in the game, so try it in practice first' : 'No clip of this throw yet'}</span></div>`}</div>${say(technique(l), `Lands after ${l.fly.toFixed(1)} seconds.`, (doors ? ` <strong class="note">${doors}</strong>` : '') + (l.fire ? ' <strong class="note">Pros throw this one onto a burning molotov to put it out. With no fire there it rolls on and ends up somewhere else.</strong>' : ''))}</li>
  </ol>
  <div class="strip">
  <div class="nums">${lineupFacts(l, q)}</div>
  <div class="game">${LOCAL ? `<button class="btn main" data-play>Open in CS2</button>` : ''}<button class="btn ${LOCAL ? '' : 'main'}" data-copy>Copy console command</button><p id="play" class="${LOCAL ? 'live' : ''}" role="status">${LOCAL ? PLAY_NOTE : window.SPOTS ? 'In a private match, type exec practice first, then paste this.' : 'In a private match, enter sv_cheats 1 in the console first, then paste this.'}</p></div>
  </div>
  <div class="info">
  ${l.up ? `<p class="fine">The ${upWords(l.up)} already in the clip ${l.up.length > 1 ? "are" : "is"} not part of this throw. Pros usually have ${l.up.length > 1 ? "them" : "it"} up around then.</p>` : ''}
  ${l.why ? `<p class="why">${esc(l.why)}</p>` : ''}
  <p class="fine">${QTXT[ql]}${FULL ? '' : ' It hasn\'t been tested in the game yet.'}${l.ex?.teams ? ` The aim shown is a real throw${l.ex.player ? ' by ' + esc(l.ex.player) : ''}, ${esc(team(l.ex.teams[0]))} against ${esc(team(l.ex.teams[1]))}, ${esc(l.ex.event)}.` : ''}</p>
  <code id="cmd">${command(l).split(/(?<=; )/).map(x => `<span>${x}</span>`).join('')}</code>
  ${foot()}</div>`;
}
const KEEPS = !LOCAL && !!window.Offline?.can;
const other = () => mode() === 'light' ? 'Dark mode' : 'Light mode';
const foot = () => `<footer class="foot"><button data-about>Where the numbers come from</button>${self === top ? `<button data-theme-to>${other()}</button>${KEEPS ? '<button data-keep>Save offline</button>' : ''}<a href="/live">Tablet</a>` : ''}</footer>`;
function drawSlab() {
  const l = st.id && LU(st.id);
  slab.dataset.page = l ? 'lineup' : st.view === 'positions' && spotOpen() ? 'position' : st.view;
  slab.innerHTML = `<div class="page">${l ? lineupHTML(l) : (st.view === 'lineups' ? lineupsHTML() : st.hold != null ? holdHTML() : st.pos == null ? positionsHTML() : positionHTML()) + foot()}</div>`;
  fit();
}
// The three steps of a throw are always on screen together, pictures and words, in the column where the list was: the map keeps all its room.
// --w sets how large the pictures are. Each has its own share of it in style.css, the aim the most, and none grows past its full 16:9.
function fit() {
  const e = $('.steps'); if (!e) return;
  const fold = parseFloat(getComputedStyle(e).getPropertyValue('--fold')), above = e.getBoundingClientRect().top - $('.lh').getBoundingClientRect().top + (narrow.matches ? 0 : parseFloat(getComputedStyle(e.parentNode).paddingTop)), room = fold - above, set = w => e.style.setProperty('--w', w + 'px');
  let lo = 60, hi = Math.ceil(e.clientWidth * 1.3); e.classList.remove('tight'); set(hi); if (e.offsetHeight <= room) return;
  set(200); e.classList.toggle('tight', e.offsetHeight > room); // a long text in a small window: without the angles and the seconds
  while (hi - lo > 1) { const w = (lo + hi) >> 1; set(w); if (e.offsetHeight <= room) lo = w; else hi = w; } set(lo);
}

/* ---- header, tray, tools ---- */
function drawChrome() {
  const seg = (o, cur, k) => Object.entries(o).map(([v, n]) => `<button data-${k}="${v}" aria-pressed="${v === cur}">${n}</button>`).join('');
  $('#views').innerHTML = seg({lineups:'Lineups', positions:'Positions'}, st.view, 'view');
  $('#sides').innerHTML = seg({t:'T<span> side</span>', ct:'CT<span> side</span>'}, st.side, 'side');
  const tile = ([k, m]) => `<button data-m="${k}" aria-pressed="${k === st.map}" >${m.name}</button>`;
  const all = Object.entries(MAPS), tray = $('#tray');
  if (!tray.firstChild) tray.innerHTML = `<div class="pool">${all.filter(x => !x[1].old).map(tile).join('')}</div><div class="pool old" role="group" aria-label="Older data"><span class="old-note">Older data</span>${all.filter(x => x[1].old).map(tile).join('')}</div>`;
  $$('#tray button').forEach(b => b.setAttribute('aria-pressed', b.dataset.m === st.map));
  const on = $(`#tray [data-m=${st.map}]`); requestAnimationFrame(() => { if (tray.scrollWidth > tray.clientWidth) tray.scrollTo({left:on.offsetLeft - tray.clientWidth / 2 + on.offsetWidth / 2, behavior:still.matches ? 'auto' : 'smooth'}); }); // a frame later: asking now would lay out the old page, which is about to go
  drawTools();
}
function drawTools() {
  const seg = (o, cur, k, name) => `<div class="seg" role="group" aria-label="${name}">${Object.entries(o).map(([v, n]) => `<button data-${k}="${v}" aria-pressed="${v === cur}">${n}</button>`).join('')}</div>`;
  $('#tools').innerHTML = `${st.id && !flat ? `<div class="seg act"><button data-replay>Replay throw</button></div>` : ''}
  ${flat ? '' : seg({'3d':'3D', top:'Top down'}, st.cam, 'cam', 'Camera') + `<div class="seg"><button data-turning aria-pressed="${turning}" title="Your own spawn at the bottom of the map, the enemy's at the top" aria-label="Turn to my side">Turn<span> to my side</span></button></div>`}<div class="seg"><button data-callouts aria-pressed="${st.callouts}">Callouts</button></div>${M().ov.low != null ? seg({upper:'Upper', lower:'Lower'}, st.level, 'level', 'Floor') : ''}${flat && tried ? '<div class="seg"><button data-try3d>Try 3D again</button></div>' : ''}${flat && !flatHand ? '' : '<div class="seg zoom"><button data-zoom="1.35" aria-label="Zoom in">+</button><button data-zoom=".74" aria-label="Zoom out">−</button><button data-reset>Reset</button></div>'}`;
}

/* ---- the sight on the aim picture: a plain crosshair, or the reticle the game draws while you hold a grenade ---- */
const sight = () => document.documentElement.dataset.sight === 'reticle' ? 'reticle' : 'cross';
const sightHTML = () => `<div class="seg" role="group" aria-label="Mark on the aim picture">${[['cross', 'Crosshair'], ['reticle', 'Lineup reticle']].map(([k, n]) => `<button data-sight="${k}" aria-pressed="${sight() === k}" aria-label="${n}" title="${n}"><i class="${k}"></i></button>`).join('')}</div>`;
function setSight(k) {
  document.documentElement.dataset.sight = k; try { localStorage.setItem('sight', k); } catch {}
  document.querySelectorAll('[data-sight]:is(button)').forEach(b => b.setAttribute('aria-pressed', b.dataset.sight === k));
}

/* ---- the map ---- */
let scene = null, flat = false, loaded = null;
// A device whose 3D turned out not to work gets the flat map at once, for a day; then a newer version may suit it. `tried` is why.
const NO3D = '3d-failed'; let tried = (() => { try { const r = JSON.parse(localStorage.getItem(NO3D)); return r && Date.now() - r.at < 864e5 ? r.why : ''; } catch { return ''; } })();
function goFlat({why, keep}) {
  tried = why; if (keep) try { localStorage.setItem(NO3D, JSON.stringify({at:Date.now(), why})); } catch {}
  const old = scene; scene = null; flat = true; try { old?.dispose(); } catch (e) { console.error(e); }
  $('#labels').replaceChildren(); $('#wait').textContent = ''; showStill(null); drawTools(); drawMap(); toast('3D does not work here, so this is the flat map');
}
// THEMES, the light of each side, and DAY, the sun over each map, are in looks.js
const root = document.documentElement, mode = () => root.dataset.theme === 'light' ? 'light' : 'dark', look = () => lookFor(st.map, root.dataset.sun, mode());
// On a touch screen the page's colours don't turn one by one: that styles every word again in every frame, far too much for a tablet. There the browser blends a picture of the page into the next one.
const COLOURS = 'bg panel lift lift-2 text mute rule strong on chip smoke molotov flash he glow glow-2 sun-x'.split(' ').map(n => '--' + n);
// the page and the 3D turn together: slowly when the sun crosses the sky, quickly for the light switch
function setLook(side, m = mode()) {
  if (root.dataset.sun === side && mode() === m) return;
  const blend = finger.matches && !still.matches && !!loaded && !document.hidden && !!document.startViewTransition, ms = root.dataset.sun === side ? 500 : blend && !scene?.sunny ? 700 : 1400; root.style.setProperty('--turn', (finger.matches ? 0 : ms) + 'ms');
  if (blend) { const was = getComputedStyle(root); COLOURS.map(c => [c, was.getPropertyValue(c)]).forEach(([c, v]) => root.style.setProperty(c, v)); root.style.setProperty('--blend', ms + 'ms'); } root.style.setProperty('--quick', '0s'); clearTimeout(setLook.t); setLook.t = setTimeout(() => root.style.removeProperty('--quick'), ms + 50); root.dataset.sun = side; root.dataset.theme = m; $('meta[name=theme-color]').content = look().ground;
  // the map is left out of that picture (data-blend in style.css): it turns meanwhile, and its old self would stay on the page beside it
  if (blend) { root.dataset.blend = ''; root.toggleAttribute('data-sunny', !!scene?.sunny); const v = setLook.v = document.startViewTransition(() => COLOURS.forEach(c => root.style.removeProperty(c))), end = () => { if (setLook.v === v) delete root.dataset.blend; }; for (const p of [v.ready, v.updateCallbackDone]) p.catch(() => {}); v.finished.then(end, end); }
  if (scene && !flat) scene.setTheme(look(), ms);
  outline();
}
const still = matchMedia('(prefers-reduced-motion: reduce)'), narrow = matchMedia('(max-width: 899px)'), touch = matchMedia('(hover: none)'), finger = matchMedia('(pointer:coarse)');
const eyeOf = l => { const s = l.stand; return {eye:[s[0], s[1], s[2] + (l.crouch ? 46 : 64)], pitch:l.pitch, yaw:l.yaw}; };
// the place you are looking at in the list: under the pointer or the keyboard, or on a phone the one you have scrolled to
function spot() {
  if (st.view === 'positions' || st.place || st.id) return null;
  const l = st.hot && LU(st.hot); if (st.over || l) return st.over || slug(l.place);
  if (!narrow.matches && !touch.matches) return null;
  const top = narrow.matches ? $('#stage').getBoundingClientRect().bottom : 0, y = top + (innerHeight - top) / 3;
  return $$('.group').find(g => { const r = g.getBoundingClientRect(); return r.top <= y && r.bottom > y; })?.dataset.g ?? null;
}
function nameSpot() { if (scene && !flat && spot() !== nameSpot.at) scene.setMarkers([...markers(), ...you(), ...others()]); }
let me = null; // where you are, when the page around this one knows: {map, x, y, z, yaw}. Without a height you stand as high as the spot nearest to you
function you() {
  if (me?.map !== st.map || st.id) return []; const far = p => Math.hypot(p.x - me.x, p.y - me.y), z = me.z ?? [...M().sides.ct.pos, ...M().sides.t.pos].reduce((a, b) => far(b) < far(a) ? b : a).z;
  return onFloor(me.x, me.y, z) ? [{key:'me', kind:'me', x:me.x, y:me.y, z, yaw:me.yaw ?? undefined, label:'You', minor:true}] : [];
}
// what the page around this one says others were seen at: {map, list:[{x, y, z, state}]}. seen: there now, lost: there last, old: no longer. And a light that runs over the floor from there (spread.js)
let marks = null, light = null; const WHO = {seen:'In sight', lost:'Last seen here', old:'Was seen here'};
function others() {
  if (marks?.map !== st.map) return []; const all = [...M().sides.ct.pos, ...M().sides.t.pos];
  return marks.list.map((m, i) => ({key:String(i), kind:m.state, x:m.x, y:m.y, z:m.z ?? all.reduce((a, b) => Math.hypot(b.x - m.x, b.y - m.y) < Math.hypot(a.x - m.x, a.y - m.y) ? b : a).z, label:WHO[m.state], minor:true})); // on both floors, as it may be either
}
function marked(d, v) { // checked: it comes from another page. -> whether there is anything new
  const fine = (a, T, n) => a instanceof T && a.length === n, n = v?.when?.length;
  if (d !== undefined) marks = d && Object.hasOwn(MAPS, d.map) && Array.isArray(d.list) ? {map:d.map, list:d.list.slice(0, 40).filter(m => m && Number.isFinite(m.x) && Number.isFinite(m.y) && Object.hasOwn(WHO, m.state)).map(({x, y, z, state}) => ({x, y, z:Number.isFinite(z) ? z : null, state}))} : null;
  if (v !== undefined) { light = v && Object.hasOwn(MAPS, v.map) && Number.isFinite(v.at) && n > 2 && n < 65536 && fine(v.when, Float32Array, n) && fine(v.born, Float32Array, n) && fine(v.corners, Int16Array, n * 3) && v.triangles instanceof Uint16Array && v.triangles.length % 3 === 0 && v.triangles.every(i => i < n) ? v : null; scene?.setSpread?.(light); }
  return d !== undefined || v !== undefined;
}
function markers() {
  const at = nameSpot.at = nameSpot.next = spot(); // only the place you opened or are looking at carries its name, so the map stays clear; the rest show which grenades they have
  const lines = st.view === 'positions' ? joins() : [], faint = st.view === 'positions' ? tiesDrawn() : []; if (st.view === 'positions') return st.id ? ranking().map((i, k) => ({key:String(i), kind:'position', x:S().pos[i].x, y:S().pos[i].y, z:S().pos[i].z, label:S().pos[i].name, n:k + 1, faint:true})).filter(m => onFloor(m.x, m.y, m.z)) : ranking().map((i, k) => [S().pos[i], i, k + 1]).map(([p, i, n]) => ({key:String(i), kind:'position', x:p.x, y:p.y, z:p.z, label:p.name, n, yaw:p.yaw ?? undefined, active:i === st.pos, dim:spotOpen() && i !== st.pos && !either(P()).includes(i) && !faint.some(([a, b]) => a === i && b === st.pos || b === i && a === st.pos), gun:awped(p) ? AWP : undefined, whose:awped(p) && Array.isArray(p.awp) && painted(p) ? p.awp : undefined, paint:painted(p), joins:lines.filter(j => j[0] === i).map(j => String(j[1])), ties:faint.filter(j => j[0] === i).map(j => String(j[1]))})).concat(st.pos != null ? [] : held().map((h, i) => ({key:'h' + i, kind:'hold', x:h.x, y:h.y, z:h.z, label:h.name, minor:true, soft:!FIRM(h.when), active:st.hold === i}))).filter(m => onFloor(m.x, m.y, m.z));
  const own = st.id && LU(st.id), lead = own ? [{key:slug(own.place), kind:'place', x:own.land[0], y:own.land[1], z:own.land[2], label:own.place, active:true}] : []; // with a lineup open the other places are still there to press, only very faint
  const gs = places().filter(g => g.key !== lead[0]?.key); if (st.place) gs.sort((a, b) => (b.key === st.place) - (a.key === st.place));
  return lead.concat(gs.map(g => ({key:g.key, kind:'place', faint:!!own, x:g.x, y:g.y, z:g.z, label:g.name, n:g.ls.length, kinds:MARKS.map(t => [t, g.ls.filter(l => markOf(l) === t).length]).filter(k => k[1]), active:g.key === st.place, dim:!own && !!st.place && g.key !== st.place, look:g.key === at, minor:!!own || g.key !== st.place && g.key !== at})).filter(m => onFloor(m.x, m.y, m.z)));
}
// at rest the model carries the eight most thrown lineups, so it explains itself; more would be a tangle
function throws() {
  if (st.id) { const l = LU(st.id); return [l, ...shown().filter(o => o.id !== l.id && (st.view === 'positions' || o.place === l.place) && onFloor(...o.land)).slice(0, 40)]; } // the others you could have opened instead, as faint points
  const s = shown().filter(l => onFloor(...l.land)); return st.view === 'positions' ? s.slice(0, 12) : st.place ? s.slice(0, 40) : s.slice(0, narrow.matches ? 4 : 8);
}
function pads() {
  if (self !== top && !narrow.matches) return {left:20, right:slab.getBoundingClientRect().width + 12, top:26, bottom:64}; // in a frame the map gets all the height there is: the buttons stand in its empty corners
  if (narrow.matches) return {left:8, right:8, top:30, bottom:$('#tools').offsetHeight + (st.id ? 22 : 12)};
  return {left:28, right:slab.getBoundingClientRect().width + 24, top:78, bottom:128};
}
// a line drawing of the map stands in while the model itself is on its way, exactly where the model will be; on a quick switch it never shows
function showStill(id) {
  const e = $('#still'), p = pads(); clearTimeout(showStill.t); e.style.setProperty('--free', `${p.top}px ${p.right}px ${p.bottom}px ${p.left}px`); if (!id) { e.classList.toggle('quick', drawn() < 900); return e.classList.remove('on'); }
  showStill.t = setTimeout(() => { e.classList.add('on'); outline(); }, e.classList.contains('on') ? 0 : 450);
}
// the one that fits the view there will be, also when that changes while the model is on its way
function outline() { if ($('#still').classList.contains('on')) sketch(st.map, st.cam === 'top', turning); }
// The model lights up inside its drawing. How many milliseconds the camera waits for the drawing to be gone: less when the view goes straight on to a throw, 0 when there is none
const drawn = () => !['on', 'in'].every(c => $('#still').classList.contains(c)) ? 0 : st.id ? 300 : 900;
// The map can turn with the side, by quarters: your own spawn at the bottom, the enemy's at the top. T_SPAWN is the way from the CT spawn to the T spawn, 0 down and 90 to the right on the usual map, from the spawn points in the map files.
const T_SPAWN = {ancient:-1, anubis:3, cache:80, dust2:-18, inferno:-68, mirage:121, nuke:-82, overpass:12, train:-128, vertigo:-11};
let turning = false; try { turning = localStorage.getItem('turning') === 'on'; } catch {}
const facing = () => turning ? T_SPAWN[st.map] + (st.side === 't' ? 0 : 180) : null;
async function drawMap() {
  if (flat && scene && loaded !== st.map) { flat = false; drawFlat(); drawTools(); } // one map failed to load: try again on the next
  if (flat || !scene) { if (!st.level) { st.level = autoFloor(); drawTools(); } return drawFlat(); }
  const id = st.map;
  if (loaded !== id) {
    loaded = id; $('#wait').textContent = `Setting up ${MAPS[id].name}`; showStill(id);
    scene.setMarkers([]); scene.setThrows([]); scene.setPads(pads()); scene.setView(st.cam);
    scene.setFacing(facing(), 0); try { await scene.loadMap(id, {ov:M().ov, name:MAPS[id].name, ground:look().ground, theme:look, drawn}); }
    catch (e) { console.error(e); if (loaded === id && !flat) { flat = true; $('#wait').textContent = ''; showStill(null); drawTools(); drawMap(); } return; }
    if (loaded !== id || flat) return; $('#wait').textContent = ''; showStill(null);
  }
  if (!st.level) { st.level = autoFloor(); if (M().ov.low != null) drawTools(); }
  outline(); scene.setPads(pads()); scene.setView(st.cam); scene.setFacing(facing()); scene.setLevel(st.level); scene.setMarkers([...markers(), ...you(), ...others()]); scene.setNames(written()); scene.setThrows(throws());
  const l = st.id && LU(st.id); scene.select(l || null, l ? eyeOf(l) : undefined);
}
function setHot(id, over = null) { st.over = over; if (st.hot === id) return nameSpot(); st.hot = id; scene && !flat && scene.setHot(id); $$('.row').forEach(r => r.classList.toggle('hot', r.dataset.l === id)); $$('.nade').forEach(n => n.classList.toggle('hot', n.dataset.l === id)); nameSpot(); }

/* flat radar, for browsers without WebGL */
const BOX = {ancient:[127,872,77,936], anubis:[153,885,27,985], cache:[31,965,176,875], dust2:[54,973,15,1004], inferno:[70,971,66,948], mirage:[78,988,95,927], nuke:[0,1023,0,1023], overpass:[163,934,20,1023], train:[29,1005,69,955], vertigo:[128,817,145,865]};
function drawFlat() {
  const box = $('#flat'); box.hidden = !flat; $('#scene').hidden = flat; if (!flat) return;
  const o = M().ov, px = (x, y) => [(x - o.x) / o.s, (o.y - y) / o.s], [a, b, c, d] = BOX[st.map], lowr = st.level === 'lower';
  const path = l => { let s = ''; for (let i = 0; i < l.path.length; i += 3) s += (i ? 'L' : 'M') + px(l.path[i], l.path[i + 1]).map(v => v.toFixed(1)).join(' '); return s; };
  const R = {smoke:144, molotov:110, flash:50, he:60};
  const pad = pads(); box.style.inset = `${pad.top}px ${pad.right}px ${pad.bottom}px ${pad.left}px`;
  box.innerHTML = `<svg viewBox="${flatBox()}" role="group" aria-label="${MAPS[st.map].name} radar"><image href="assets/${st.map}-${lowr ? 'lower' : 'radar'}.png" width="1024" height="1024"/><image class="lit" width="1024" height="1024"/>
  ${throws().map(l => { const [x, y] = px(l.land[0], l.land[1]); if (st.id && l.id !== st.id) { const o = LU(st.id), far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]), [u, v] = far(l.land, o.land) > far(l.path, o.path) ? [x, y] : px(l.path[0], l.path[1]); return `<g class="nade faint ${l.type}" data-l="${l.id}"><path class="arc" d="${path(l)}"/><circle cx="${u}" cy="${v}" r="7"/></g>`; } return `<g class="nade ${l.type}" data-l="${l.id}"><path class="hit" d="${path(l)}"/><path class="arc" d="${path(l)}"/><circle cx="${x}" cy="${y}" r="${st.id ? R[l.type] / o.s : 8}"/></g>`; }).join('')}
  ${['ties', 'joins'].flatMap(how => markers().flatMap((m, _, all) => (m[how] || []).map(k => all.find(o => o.key === k)).filter(Boolean).map(o => { const [x, y] = px(m.x, m.y), [u, v] = px(o.x, o.y); return `<path class="join ${how === 'ties' ? 'soft' : ''}" d="M${x} ${y}L${u} ${v}"/>`; }))).join('')}
  ${markers().filter((m, i) => i < 20 || m.faint || m.kind === 'hold').map(m => { const [x, y] = px(m.x, m.y); if (m.kind === 'hold') return `<g class="pin dot ${m.soft ? 'soft' : ''} ${m.active ? 'on' : ''}" data-hold="${m.key.slice(1)}" tabindex="0" role="button" aria-label="${esc(m.label)}" transform="translate(${x} ${y})"><circle r="7"/>${m.active ? `<text y="-18">${esc(m.label)}</text>` : ''}</g>`; return `<g class="pin ${m.active ? 'on' : ''} ${m.faint ? 'faint' : ''} ${isLow(m.z) !== lowr && o.low != null ? 'away' : ''}" ${m.kind === 'place' ? `data-place="${m.key}"` : `data-p="${m.key}"`} tabindex="0" role="button" aria-label="${esc(m.label)}${m.gun ? ', often held with an AWP' : ''}" transform="translate(${x} ${y})"><circle r="${m.faint && m.kind === 'place' ? 8 : 17}"/><text>${m.faint && m.kind === 'place' ? '' : m.n ?? ''}</text>${m.gun ? `<g transform="translate(11.6 11.6) rotate(-45) scale(.3) translate(-44 -14)">${m.gun.replace('<svg', '<svg width="88" height="28"')}</g>` : ''}</g>`; }).join('')}${you().map(m => { const [x, y] = px(m.x, m.y); return `<path class="you" d="${m.yaw == null ? 'M-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0z' : 'M20 0L-13 14L-6 0L-13-14z'}" transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${-(m.yaw ?? 0)})"/>`; }).join('')}${others().map(m => { const [x, y] = px(m.x, m.y).map(v => v.toFixed(1)); return m.kind === 'lost' ? `<text class="who lost" x="${x}" y="${+y + 9}">?</text>` : `<path class="who ${m.kind}" d="M0-10L10 0L0 10L-10 0z" transform="translate(${x} ${y})${m.kind === 'old' ? ' scale(.5)' : ''}"/>`; }).join('')}${said(px)}</svg>`; flatLight();
}
// the light on the flat map, a picture of a quarter of its size that is made again twice a second
function flatLight() {
  clearTimeout(flatLight.t); const e = $('#flat .lit'); if (!e || !flat) return; if (light?.map !== st.map) return e.removeAttribute('href'); const N = 256, v = light, k = 4 * M().ov.s, o = M().ov;
  if (flatLight.of !== v) {
    flatLight.of = v; const g = flatLight.g = new Float32Array(N * N).fill(Infinity), b = flatLight.b = new Float32Array(N * N), X = i => (v.corners[i * 3] - o.x) / k - .5, Y = i => (o.y - v.corners[i * 3 + 1]) / k - .5;
    for (let j = 0; j < v.triangles.length; j += 3) { const [p, q, r] = v.triangles.subarray(j, j + 3), x = [X(p), X(q), X(r)], y = [Y(p), Y(q), Y(r)], n = (x[1] - x[0]) * (y[2] - y[0]) - (y[1] - y[0]) * (x[2] - x[0]); if (!n) continue;
      for (let c = Math.max(0, Math.ceil(Math.min(...y))); c <= Math.min(N - 1, Math.max(...y)); c++) for (let a = Math.max(0, Math.ceil(Math.min(...x))); a <= Math.min(N - 1, Math.max(...x)); a++) { const s = ((x[1] - a) * (y[2] - c) - (y[1] - c) * (x[2] - a)) / n, t = ((x[2] - a) * (y[0] - c) - (y[2] - c) * (x[0] - a)) / n, w = s * v.when[p] + t * v.when[q] + (1 - s - t) * v.when[r]; if (s >= 0 && t >= 0 && s + t <= 1 && w < g[c * N + a]) { g[c * N + a] = w; b[c * N + a] = v.born[p]; } } }
  }
  const c = flatLight.c ||= Object.assign(document.createElement('canvas'), {width:N, height:N}), x = c.getContext('2d'), p = x.createImageData(N, N), now = (Date.now() - v.at) / 1000;
  for (let i = 0; i < N * N; i++) { const t = now - flatLight.g[i]; if (t > 0) p.data.set([255, 62, 52, 255 * (.42 + .45 * Math.exp(-t / .45)) * Math.max(.4, Math.min(1, 1.9 - (now - flatLight.b[i]) / 16))], i * 4); }
  x.putImageData(p, 0, 0); e.setAttribute('href', c.toDataURL()); flatLight.t = setTimeout(flatLight, 500);
}
function said(px) { // the callouts on the flat map: one that would cover an earlier one is left out
  const done = markers().map(m => [...px(m.x, m.y), 18, 18]); return written().map(n => { const [x, y] = px(n.x, n.y), w = n.name.length * 3.6 + 4, h = 9; if (done.some(o => Math.abs(o[0] - x) < o[2] + w && Math.abs(o[1] - y) < o[3] + h)) return ''; done.push([x, y, w, h]); return `<text class="said" x="${x}" y="${y + 4}">${esc(n.name)}</text>`; }).join('');
}
// The flat map moves under the fingers like the 3D one: x, y is the radar point in the middle, k how far it is zoomed in
const fv = {map:null}; let flatHand = null;
function flatBox() {
  const [a, b, c, d] = BOX[st.map], w = b - a + 20, h = d - c + 20; if (fv.map !== st.map) Object.assign(fv, {map:st.map, x:(a + b) / 2, y:(c + d) / 2, k:1});
  return `${fv.x - w / 2 / fv.k} ${fv.y - h / 2 / fv.k} ${w / fv.k} ${h / fv.k}`;
}
function flatMove(u, v, k) { const [a, b, c, d] = BOX[st.map], was = flatBox(); fv.k = Math.max(1, Math.min(k, 8)); fv.x = Math.max(a, Math.min(u, b)); fv.y = Math.max(c, Math.min(v, d)); const box = flatBox(); $('#flat svg')?.setAttribute('viewBox', box); return box !== was; }
function flatZoom(f) { if (!f) fv.map = null; flatBox(); flatMove(fv.x, fv.y, fv.k * (f || 1)); }
function flatTouch() {
  const box = $('#flat'); let held = null, frame = 0, last = 0;
  const from = (x, y, k) => { const [a, b, c, d] = BOX[st.map], W = box.clientWidth, H = box.clientHeight, s = Math.min(W / (b - a + 20), H / (d - c + 20)) * k; return [(x - W / 2) / s, (y - H / 2) / s]; }; // radar units from the middle to a pixel
  const cam = {
    turns: () => false, tap: () => false, miss: () => missed('touch'), // the pins and throws answer their own taps
    wake() { frame ||= requestAnimationFrame(t => { const dt = Math.min(t - last, 50); last = t; frame = 0; flatHand.step(dt); }); },
    begin(x, y) { flatBox(); const [u, v] = from(x, y, fv.k); held = {map:st.map, u:fv.x + u, v:fv.y + v, k:fv.k}; },
    hold(x, y, z) { if (held?.map !== st.map) return 'gone'; const k = Math.max(1, Math.min(held.k * z, 8)), [u, v] = from(x, y, k); return flatMove(held.u - u, held.v - v, k); },
    zoomTo(x, y, f) { cam.begin(x, y); cam.hold(x, y, f); },
  };
  flatHand = Maquette.attachTouch(box, null, cam, still.matches);
}
{ let mouse = false; const box = $('#flat'); box.addEventListener('pointerdown', e => { mouse = e.pointerType === 'mouse'; }); box.addEventListener('click', e => { if (mouse && e.detail < 2 && !e.target.closest('.pin,.nade')) missed('mouse'); }); } // a finger's tap comes through miss

/* ---- the callout under the mouse ---- */
// callouts.js holds the name of every bit of floor, in squares. Where floors lie above each other the one nearest to z counts
const ground = {};
// the callouts to write on the map, once you switch them on
const written = () => { const c = st.callouts && window.CALLOUTS?.[st.map]; return c ? c.spots.map(([n, x, y, z]) => ({name:c.names[n], x, y, z})).filter(n => flat ? M().ov.low == null || isLow(n.z) === (st.level === 'lower') : onFloor(n.x, n.y, n.z)) : []; };
function calloutAt(map, x, y, z) {
  const c = window.CALLOUTS?.[map]; if (!c) return null;
  const g = ground[map] ||= c.runs.flatMap((k, i) => i % 2 ? [] : Array(c.runs[i + 1]).fill(k));
  const u = Math.floor(x / 32) - c.x, v = Math.floor(y / 32) - c.y, k = u >= 0 && u < c.w && v >= 0 && c.kinds[g[v * c.w + u]]; if (!k?.length) return null;
  let best = 0; for (let i = 2; i < k.length; i += 2) if (Math.abs(k[i + 1] * 32 - z) < Math.abs(k[best + 1] * 32 - z)) best = i; return c.names[k[best]];
}
{
  const box = $('#callout'), text = box.firstChild, stage = $('#stage'); let mouse = null, frame = 0, gone = 0, shown = '';
  const name = () => {
    if (!mouse || loaded !== st.map && !flat) return null;
    if (!flat) { const p = scene?.at(mouse.x, mouse.y); return p && calloutAt(st.map, ...p); }
    const m = $('#flat svg')?.getScreenCTM(), o = M().ov; if (!m) return null; const p = new DOMPoint(mouse.x, mouse.y).matrixTransform(m.inverse()); return calloutAt(st.map, o.x + p.x * o.s, o.y - p.y * o.s, st.level === 'lower' ? -1e6 : 1e6);
  };
  const say = () => { frame = 0; const n = name();
    if (!n) { gone ||= setTimeout(() => { box.classList.remove('on'); gone = 0; }, mouse ? 160 : 0); return; } // a thin gap between two places does not make it blink
    clearTimeout(gone); gone = 0; if (shown !== st.map + n) {
      const was = box.classList.contains('on'); shown = st.map + n; const also = window.CALLOUTS[st.map].also?.[n]; text.innerHTML = esc(n) + (also ? `<i>${esc(also)}</i>` : ''); const w = text.offsetWidth; if (!was) box.style.transition = 'none'; box.style.width = w + 'px';
      const tools = $('#tools'), mid = box.offsetLeft, side = w / 2 + 12, met = [...tools.children].some(e => { const l = e.offsetLeft + tools.offsetLeft; return l < mid + side && l + e.offsetWidth > mid - side; });
      box.style.bottom = met ? stage.clientHeight - tools.offsetTop + 8 + 'px' : '';
      if (!was) { box.offsetWidth; box.style.transition = ''; } }
    box.classList.add('on'); };
  const ask = () => { frame ||= requestAnimationFrame(say); };
  stage.addEventListener('pointermove', e => { if (e.pointerType === 'touch') return; const r = flat ? {left:0, top:0} : stage.getBoundingClientRect(); mouse = e.target.closest('#tools') ? null : {x:e.clientX - r.left, y:e.clientY - r.top}; ask(); });
  stage.addEventListener('pointerleave', () => { mouse = null; ask(); });
  calloutAt.again = () => { if (mouse) ask(); }; // the map turns, zooms or changes under a mouse that rests
}

/* ---- state and address ---- */
// the order of each list when links still said "position 3"
const WAS = {ancient:{ct:[6,11,4,2,0,8,7,1,5,3],t:[4,10,3,0,2,8,1,6,5,7]},anubis:{ct:[0,3,12,1,2,7,6,4,8,5],t:[6,2,10,1,0,8,5,4,3,9]},cache:{ct:[0,2,5,6,3,1,10,7,8,4],t:[1,2,0,7,6,8,5,4,12,3]},dust2:{ct:[2,5,0,7,4,1,3,9,8,6],t:[5,0,6,1,3,10,4,2,9,7]},inferno:{ct:[1,4,5,0,9,3,7,2,10,6],t:[3,5,9,8,0,7,1,6,2,4]},mirage:{ct:[2,3,6,0,1,5,4,7,10,9],t:[1,3,0,2,4,11,8,9,6,5]},nuke:{ct:[0,7,10,3,4,5,6,1,2,8],t:[4,10,9,2,0,6,3,5,1,7]},overpass:{ct:[4,0,6,3,5,1,7,8,9,2],t:[5,7,8,3,1,6,0,2,4,9]},train:{ct:[2,5,3,0,4,8,1,6,7,9],t:[4,13,1,2,0,6,7,5,3,8]},vertigo:{ct:[3,1,4,2,0],t:[2,4,1,0,3]}};
const filter = () => ({type:st.type, q:st.q, spawn:st.spawn, block:st.block}); // kept with the history entry, so Back returns to the same search
function address() { return `#${st.map}/${st.side}/${st.buy === 'full' ? '' : st.buy + '/'}${st.view === 'positions' ? 'positions/' + (st.hold != null ? holdKey(P()) : st.pos == null ? 'all' : 'c' + P().c) : 'lineups/' + (st.place || 'all')}${st.id ? '/' + st.id : ''}`; }
// inside another page: say where you are and when you touch the map, and take dark or light from that page
const tell = (touched = false) => { if (self !== top) parent.postMessage({book:1, at:address(), open:!!st.id || spotOpen(), touched}, '*'); };
if (self !== top) {
  addEventListener('message', e => {
    if (e.source !== parent) return; const {theme, sky, me:at, marks:who, light:lit} = e.data || {}, n = v => Number.isFinite(v) ? v : null; if (['dark', 'light'].includes(theme)) setLook(st.side, theme);
    if (Array.isArray(sky) && sky.length === 4 && sky.every(Number.isFinite)) for (const [k, v] of Object.entries({'sky-x':sky[0], 'sky-y':sky[1], 'sky-w':sky[2], 'sky-h':sky[3], 'sky-m':Math.max(sky[2], sky[3]), above:$('#stage').getBoundingClientRect().top + scrollY})) root.style.setProperty('--' + k, v + 'px');
    if (at !== undefined) { me = at && Object.hasOwn(MAPS, at.map) && n(at.x) != null && n(at.y) != null ? {map:at.map, x:at.x, y:at.y, z:n(at.z), yaw:n(at.yaw)} : null; }
    if (marked(who, lit) || at !== undefined) { if (flat) drawFlat(); else if (scene && loaded === st.map) scene.setMarkers([...markers(), ...you(), ...others()]); }
  });
  for (const t of ['pointerdown', 'keydown']) addEventListener(t, () => tell(true), {capture:true, passive:true});
}
// Back pressed while the page still glides to what was opened: the rest of that glide would carry the row away again
let glide = -1e4;
function stayOn(row) {
  const end = new AbortController(), {signal} = end; setTimeout(() => end.abort(), 1000);
  for (const t of ['pointerdown', 'wheel', 'keydown', 'popstate']) addEventListener(t, () => end.abort(), {signal, capture:true, passive:true});
  addEventListener('scroll', () => row.isConnected ? row.scrollIntoView({block:'center', behavior:'instant'}) : end.abort(), {signal});
}
// On a touch screen the page answers a tap first and the map follows right after: both at once kept a tablet busy for a quarter of a second
const soon = f => { cancelAnimationFrame(soon.f); clearTimeout(soon.t); soon.f = requestAnimationFrame(() => { soon.t = setTimeout(f); }); };
function go(change, {push = true, focus = true, onMap = false} = {}) { // onMap: a phone shows the map, not the list
  if (change.pos != null && !('hold' in change)) change = {...change, hold:null}; else if (change.hold != null) change = {...change, pos:null};
  const before = {...st}; Object.assign(st, change, {hot:null, over:null});
  if (st.id && !LU(st.id)) st.id = null;
  if (st.spawn && (before.map !== st.map || before.side !== st.side) && !('spawn' in change)) st.spawn = true; // another map's or side's spawn says nothing here
  if (before.map !== st.map) st.want = 'upper'; // want: the floor you chose yourself, which you come back to
  if (['map', 'side', 'buy', 'view', 'id', 'place', 'pos', 'hold'].some(k => before[k] !== st[k])) st.level = null; // drawMap picks the floor once the model is there
  if (push && address() !== location.hash) history.pushState(filter(), '', address()); else history.replaceState(filter(), '');
  const l = st.id && LU(st.id);
  document.title = `${l ? l.name : `${MAPS[st.map].name} ${SIDES[st.side]} ${st.view}${st.buy === 'full' ? '' : ' on ' + BUYIN[st.buy]}`}: CS2 Guide`;
  const samePage = before.map === st.map && before.side === st.side && before.buy === st.buy && before.view === st.view && before.id === st.id && before.pos === st.pos && before.hold === st.hold;
  setLook(st.side); root.toggleAttribute('data-lineup', !!l); drawChrome(); drawSlab(); finger.matches && scene && !flat && loaded ? soon(drawMap) : drawMap(); tell();
  const samePlace = samePage && before.place === st.place;
  if (!samePlace) { go.at = performance.now(); slab.scrollTop = 0; if (l || onMap && narrow.matches) scrollTo({top:0, behavior:'instant'}); else if (push && narrow.matches && (st.id || st.place || spotOpen())) { glide = performance.now(); slab.scrollIntoView({behavior:still.matches ? 'auto' : 'smooth', block:'start'}); } }
  if (!focus || samePlace) return;
  const back = before.id && !st.id && $(`.row[data-l="${before.id}"]`) || (before.pos != null && !spotOpen() && !st.id && $(`.rank[data-p="${before.pos}"]`)) || (before.hold != null && !spotOpen() && !st.id && $(`#slab [data-hold="${before.hold}"]`)) || (before.place && !st.place && !st.id && $(`.group h2 [data-place="${before.place}"]`));
  if (back) { back.focus({preventScroll:true}); back.scrollIntoView({block:'center'}); if (performance.now() - glide < 1500) stayOn(back); }
  else if (st.id || st.place || spotOpen()) slab.querySelector('h1')?.focus({preventScroll:true});
}
function read(ev) {
  let h = location.hash.slice(1); try { h = decodeURIComponent(h); } catch {}
  const a = h.split('/'), buy = a[2] !== 'full' && BUYS[a[2]] ? a.splice(2, 1)[0] : 'full', n = {buy, map:'mirage', side:'t', view:a[2] === 'lineups' || a[3] ? 'lineups' : 'positions', pos:null, hold:null, place:null, id:null, type:'all', q:'', spawn:false, block:false, ...(ev?.state || history.state || {})};
  if (MAPS[a[0]]) n.map = a[0]; if (SIDES[a[1]]) n.side = a[1];
  const last = a[a.length - 1], own = a.length > 3 && last.match(/-(t|ct)-/); if (own) n.side = own[1]; // a lineup belongs to one side
  const spot = a[2] === 'positions' && a[3]?.match(/^h-([a-zA-Z]+)-(-?\d+)_(-?\d+)$/);
  if (spot) { // one of the quiet dots, by the part of the round and its place
    const h = {when:spot[1], x:+spot[2], y:+spot[3]}, side = D.maps['de_' + n.map].sides[n.side]; if (sameHold(h, n.buy, side) < 0) n.buy = Object.keys(BUYS).find(b => sameHold(h, b, side) >= 0) || n.buy; // it is only held on another buy now
    const i = sameHold(h, n.buy, side); n.view = 'positions'; if (i >= 0) n.hold = i; else if (own) n.view = 'lineups';
  }
  else if (a[2] === 'positions' || /^\d+$/.test(a[2])) { // a spot by its own number, c6. Older links have its place in the list as it was then
    const k = a[2] === 'positions' ? a[3] : a[2], c = /^c\d+$/.test(k) ? +k.slice(1) : WAS[n.map]?.[n.side]?.[k - 1], on = D.maps['de_' + n.map].sides[n.side].on, at = b => { const ps = on[b].pos, i = ps.findIndex(p => p.c === c); return i < 0 ? ps.findIndex(p => p.was?.includes(c)) : i; }; // a spot that got another number knows its old ones
    if (c != null && at(n.buy) < 0) n.buy = Object.keys(BUYS).find(b => on[b].pos.length && at(b) >= 0) || n.buy; // it only matters on another buy now
    const i = c == null ? -1 : at(n.buy);
    n.view = 'positions'; if (i >= 0) n.pos = i; else if (own) n.view = 'lineups';
  }
  else if (a[3] && a[3] !== 'all' && !/^\d+$/.test(a[3])) n.place = a[3];
  if (own) n.id = last;
  go(n, {push:false, focus:!!ev});
  if (st.place && !places().some(g => g.key === st.place)) go({place:null}, {push:false, focus:false});
  if (location.hash.length > 1 && address() !== location.hash) history.replaceState(filter(), '', address()); // a link that no longer exists shows where it really led
}
/* results change under the search box without redrawing it, so typing keeps its place */
function refind() { history.replaceState(filter(), ''); $('#found').innerHTML = foundHTML(); drawMap(); }

/* ---- dialogs ---- */
const pic = $('#pic'), about = $('#about');
function openPic(list, caps, i = 0) {
  const l = st.id && LU(st.id), c = caps[i], note = !l ? '' : /down/i.test(c) ? 'Look straight down and match the ground to this picture.' : /stand/i.test(c) ? l.where || 'Stand at ' + low(l.from) : /throw/i.test(c) ? technique(l) : l.aim || 'Put your crosshair on the mark';
  pic.innerHTML = `<div class="shot ${!/view|aim|up close|down/i.test(caps[i]) ? '' : st.id ? 'aim' : 'sight'}">${/\.mp4$/.test(list[i]) ? `<video ${finger.matches ? '' : 'controls'} autoplay muted loop playsinline src="${list[i]}" aria-label="The throw, recorded in the game"></video>` : `<img src="${list[i]}" alt="${esc(c)}">`}</div><div class="bar">${list.length > 1 ? `<div class="seg">${caps.map((c, k) => `<button data-show="${k}" aria-pressed="${k === i}">${esc(c)}</button>`).join('')}</div>` : ''}<p>${esc(note)}</p>${/aim|up close/i.test(c) && l ? sightHTML() : ''}</div><button class="x" data-x aria-label="Close"></button>`;
  pic.list = list; pic.caps = caps; pic.at = i; if (!pic.open) { pic.style.translate = ''; pic.showModal(); history.pushState({...history.state, pic:1}, ''); } pic.querySelector(`[data-show="${i}"]`)?.focus(); // on the tabs, not in the clip, so the arrow keys go through them
}
// The large picture is a step in the history, so the Back gesture closes it and the lineup stays. Every other way out takes that same step back
function leavePic() { if (pic.leaving) return; if (history.state?.pic) { pic.leaving = true; history.back(); } else pic.close(); }
pic.addEventListener('cancel', ev => { ev.preventDefault(); leavePic(); });
pic.addEventListener('close', () => { pic.innerHTML = ''; if (history.state?.pic) leavePic(); }); // the browser closed it by itself
// A finger: down lets go of the picture, sideways goes to the next one, a tap closes it (the click below). Zoomed in with two fingers, it only moves the picture
{ let from = null; const zoomed = () => (visualViewport?.scale ?? 1) > 1.02, drop = () => { from = null; pic.style.translate = ''; };
  visualViewport?.addEventListener('resize', () => pic.classList.toggle('zoomed', zoomed()));
  pic.addEventListener('pointerdown', ev => { if (!ev.isPrimary) return drop(); pic.swiped = false; if (ev.pointerType !== 'mouse' && !zoomed()) from = [ev.clientX, ev.clientY]; });
  pic.addEventListener('pointermove', ev => { if (!from || !ev.isPrimary) return; const x = ev.clientX - from[0], y = ev.clientY - from[1]; if (Math.hypot(x, y) > 12) pic.swiped = true; pic.style.translate = y > 12 && y > Math.abs(x) ? `0 ${y}px` : ''; });
  pic.addEventListener('pointerup', ev => { if (!from || !ev.isPrimary) return; const x = ev.clientX - from[0], y = ev.clientY - from[1], n = pic.list.length; from = null;
    if (y > 70 && y > Math.abs(x)) return leavePic(); pic.style.translate = ''; if (n > 1 && Math.abs(x) > 50 && Math.abs(x) > Math.abs(y)) openPic(pic.list, pic.caps, (pic.at + (x < 0 ? 1 : n - 1)) % n); });
  pic.addEventListener('pointercancel', drop); }
function openAbout() {
  const order = '<p>Used is the share of rounds where someone stays at the spot for three seconds or more: for CTs 8 to 40 seconds into the round, for Ts from 8 seconds until the plant. Moving around within about 5 metres counts, so open spots are not counted too low, and crossing it does not. Where two spots are close together, a player counts for the nearer one. Won is how often the team wins when a player there meets the first enemy. The recordings used for first enemies cover the first 75 seconds of a round, so later ones are missing. Counted over every round it is held, most spots would win about as often as the side does.</p><p>The numbers go by use, because that holds up: two halves of the matches give nearly the same order on full buys, and a fairly similar one on the other buys. For Ts it often shows where they wait, not where they fight. A lower spot is not a worse one. Pros win about as often from nearly every spot, and use does not go with winning.</p><p>Rounds won puts the highest win rates first, with spots that have few rounds pulled toward average. Spots differ by less than luck alone moves them, so two halves of the matches give quite different orders.</p><p>Kills orders them by how many kills a player gets per round from that first moment on. About half of the gaps between spots are luck. Kills per death is pulled toward average where there are few rounds. Win the first fight counts the kills and deaths of the first six seconds after the first enemy appears.</p><p>The bars show where a position sits among the numbered positions on that side, on the same map and buy. The left end is the lowest of them, the right end the highest, and the line in the middle is the average; for rounds won it is how often the side wins. A full half means none is further out on that side. Green is better than average and red is worse; white is neither. A faint bar is a gap small enough to be luck. The clock counts down as in the game, so right is earlier in the round. A dot is compared with the dots held in the same part of the round, and a lineup with the others of its kind on that map, side and buy.</p><p>Joined CT spots are both held in under a tenth of the moments either one is, and the same players switch between them. How often a spot is covered comes from every player\'s place 15, 20 and 30 seconds into the round, while all five are alive. Teams win about as often with a spot empty or doubled up, so nothing here says which ones you must cover. For Ts, a teammate counts as with you within about 17 metres, when the first enemy appears or, for the small dots, after three seconds there. No spot is alone most of the time, so often alone means at least 30% of the time, against 13% at a typical spot.</p><p>Player colours split every full buy round into five jobs, by where each CT spends the round until it is decided. Spots one player switches between get one colour, even far apart. Two team mates who trade places keep two. Part of a ring is grey where players who rarely use the spot add up to a real share of it. Real teams differ, so read it as the usual split, and as a rough one on Cache, Vertigo, Overpass and Train, which have fewer rounds.</p><p>The small dots are spots pros hold for at least three seconds that are not close to a numbered one, in full buys. Early is 8 to 40 seconds into the round, and later is from then until the plant. The share counts rounds that got that far. After a plant it counts the plants early enough for the recording to show what came next, also when the CTs save. Their wins count every round the spot is held. Late in a round and after a plant that is nearly always above the side\'s average, because someone has to be alive to hold it, so those dots only compare with each other. Their kills, deaths and survival count from the moment a player settles there until the round ends. Win the fights here counts only kills and deaths on the spot itself.</p><p>The dashed lines of an open CT spot: a player moves there from another part of the map while several Ts are near it and the round is still open. Moves during the setup, after the plant, near the end or to save are not counted. Players also move out of habit, so a line is only drawn when it happens clearly more often than it would with the Ts somewhere else, and in at least 5% of the rounds someone plays there. For Ts they join up to six pairs of spots that different players fill at the same moment more often than chance.</p>';
  const t = D.totals, sec = (h, p) => `<section><h3>${h}</h3>${p}</section>`;
  about.innerHTML = `<header><h2 id="about-title" tabindex="-1">Where the numbers come from</h2><button class="btn" data-x>Close</button></header><p class="fact"><b>${num(t.games)}</b> professional games</p><div class="cols">
  ${sec('The games', `<p>${FULL ? `Positions come from the full recordings of ${num(t.demos)} games, every one we could find at this level: top events, plus other matches with a ranked team. Smaller events are left out, because their players stand in other places. ` : 'From the CS2 S-Tier Demos data set. '}Most maps use games from the Austin Major in June 2025 to the Singapore Major in December 2026. Anubis starts in January 2026 and Cache in July 2026, when they returned. Overpass stops in June 2026, Train covers 2025, and Vertigo 2023 and 2024, so those three may have changed since. The aim shown for a lineup can come from an older match, such as the 2024 and 2025 Majors.</p><p>On ${MAPS[st.map].name}: ${num(M().games)} games from ${M().events} events, ${esc(M().first)} to ${esc(M().last)}.</p>`)}
  ${sec('What they can\'t tell you', `<p>Most win rate gaps are smaller than their margin of error, so treat them as a hint. Good teams also pick good spots, so a high win rate doesn't prove the spot caused it. Names and aim tips were written by AI from pictures and coordinates${FULL ? '' : ', and the lineups haven\'t been tested in the game'}. A map update can break a lineup.</p>`)}
  ${sec('Positions', FULL ? '<p>For every player in a round, the first moment an enemy is on their screen with nothing in between. Those moments are grouped by where the player stands and looks, and every spot that comes up in at least 7% of full-buy rounds gets a number.</p><p>A place watched from several angles, like cave on Ancient, counts all of them together. CTs also get a number where someone holds early, or is already waiting when the first enemy appears, in at least 20% of rounds. For Ts it is 5% already waiting. Ground that players only run through, and spots nearly the same as the one next to them, get no number.</p><p>The small dots are other spots held for three seconds or more in at least a fifth of rounds, or 13% for later ones.</p>' + order : '<p>Player locations 20 seconds into full-buy rounds, grouped by spot.</p>' + order)}
  ${FULL ? sec('Full buys, half buys, ecos and pistols', '<p>Everything opens on full buys: rounds where both teams have at least about $3,700 to $4,000 of kit per player. An SMG or shotgun in such a round counts, because someone chose it for that spot, but a player with no main gun or no armour does not.</p><p>A half buy or an eco goes by the team\'s average, because that decides the plan, even when one player has more. It counts only against a team that has guns. When one side can afford more, the round counts only for the side with less, since almost any spot wins the other way round. The counts of how often a lineup is thrown leave those rounds out too.</p>') : ''}
  ${sec('Lineups', FULL ? '<p>Every throw that at least five different pros repeat from the same spot with the same aim (three on Cache, Overpass, Train and Vertigo, and for instant smokes). Only near copies are merged. The order is how many rounds of the buy in view it was thrown in. A throw counts when the feet, the aim and the landing are close to the lineup\'s own, so that is more than the throws with exactly this aim. How often the round is won mostly says when a grenade is thrown: late ones are thrown by players who are still alive.</p>' : '<p>Throws that pros repeat from the best positions. Each aim is a real throw from a match, and the order is how many throws share that spot and aim. The share next to a position is wider: it counts rounds where a player from that position landed that grenade there within 75 seconds, from any aim.</p>')}
  ${sec('Practising', window.SPOTS ? `<p>Start a private match on the map and open the console. Type <code>exec practice</code> once, then paste a lineup's command. <code>nades</code> gives you grenades, <code>again</code> rethrows the last one, <code>clearnades</code> removes smoke and fire, and <code>noclip</code> lets you fly. On another PC, copy <a href="practice.cfg" download>practice.cfg</a> into CS2's <code>game/csgo/cfg</code> folder first.</p><p>On your own PC, open the site with <code>Start CS2 Guide.cmd</code> for a one-click button. That copy of CS2 is for local play only, so restart the game before you queue online.</p>` : '<p>Start a private match on the map, open the console and paste this once, then paste a lineup\'s command.</p><p><code>sv_cheats 1; mp_warmup_end; mp_freezetime 0; mp_roundtime_defuse 60; sv_infinite_ammo 1; sv_grenade_trajectory_prac_pipreview 1</code></p>')}
  ${sec('The models and pictures', `<p>Built from the map files in a CS2 install, with the roofs cut off and the walls shortened. The full walls and roofs still cast their shade, and daylight through doors, windows and skylights, light off the walls and the maps\' own lamps were followed through the whole map, so light falls where it would in the real one. ${t.ingame ? 'Pictures and clips were recorded in CS2.' : 'The pictures are rendered from the same files, so lighting and sky differ from the game.'} Smoke and fire are drawn at their real size, and each flight path comes from a match.</p><p>A player stands on every spawn point a five against five match can use, facing the way the game starts them. These are the spawns in Valve\'s own map files, used by Premier and Competitive. No list from FACEIT was found, so a difference there would not show.</p><p>Match data: weyoung-open-lab/cs2-s-tier-demos, and from Hugging Face blanchon/opencs2_dataset_demo, Malekbennabi3/CS2_MAJOR and skkwowee/chimera-cs2. Not affiliated with Valve, HLTV or any team. Non-commercial, research use only.</p>`)}</div>`;
  about.showModal(); about.scrollTop = 0;
}
/* ---- keeping maps on this device (offline.js) ---- */
const keep = $('#keep'), SIZE = b => b >= 1e9 ? (b / 1e9).toFixed(1) + ' GB' : Math.max(1, Math.round(b / 1e6)) + ' MB';
const ENDS = {FULL:'There isn\'t enough room on this device.', WIFI:'Waiting for Wi-Fi.', OFFLINE:'The connection was lost. It goes on when you open the guide again.', ELSEWHERE:'The maps are being saved in another tab.'};
async function openKeep() {
  keep.innerHTML = `<header><h2 id="keep-title" tabindex="-1">Save offline</h2><button class="btn" data-x>Close</button></header><div id="kept"><p>Looking at what is saved...</p></div><div id="apps"></div>`;
  keep.showModal(); drawApps(); clearTimeout(openKeep.t); await drawKept();
}
async function drawKept() {
  let s; try { s = await Offline.state(); if (!Object.keys(MAPS).some(m => s.groups[m])) throw 0; } catch { $('#kept').innerHTML = '<p>The list of maps could not be reached. Try again with a connection.</p>'; return; }
  if (!keep.open) return;
  const maps = Object.keys(MAPS).filter(m => s.groups[m]), g = m => s.groups[m], here = m => g(m)[0] >= g(m)[1], mine = m => s.wanted.includes(m), left = maps.filter(m => !mine(m)), sum = (ms, n) => ms.reduce((a, m) => a + g(m)[n], 0);
  const shape = JSON.stringify([maps.map(m => [mine(m), here(m)]), s.busy, s.end]);
  if (drawKept.shape !== shape || !$('#kept .kept')) { drawKept.shape = shape; const at = document.activeElement?.dataset?.save ?? document.activeElement?.dataset?.drop;
    $('#kept').innerHTML = `<p>Saved maps work with no connection, with every picture and clip, and open a little faster.</p>
    <div class="all">${s.busy && s.wanted.length ? `<div class="bar" role="progressbar" aria-label="Saved so far" aria-valuemin="0" aria-valuemax="100"><i></i></div><p class="far"></p><button class="btn" data-quit>Stop</button>` : left.length ? `<button class="btn main" data-save="${left.join()}">${left.length < maps.length ? 'Save the rest' : 'Save every map'}, ${SIZE(sum(left, 1) - sum(left, 0))}</button>` : '<p>Every map is saved.</p>'}</div>
    ${ENDS[s.end] && (s.end === 'FULL' || maps.some(m => mine(m) && !here(m))) ? `<p role="status">${ENDS[s.end]}</p>` : s.busy && s.wanted.length && !Offline.app ? '<p>Keep this page open until it is done.</p>' : ''}
    <ul class="kept">${maps.map(m => `<li><b>${MAPS[m].name}</b><span>${SIZE(g(m)[1])}</span>${mine(m) ? `<span class="is">${here(m) ? 'Saved' : ''}</span><button class="btn" data-drop="${m}">Remove</button>` : `<button class="btn" data-save="${m}">Save</button>`}</li>`).join('')}</ul>`;
    if (at) ($(`#kept [data-save="${at}"], #kept [data-drop="${at}"]`) || $('#keep-title')).focus({preventScroll:true}); }
  const bar = $('#kept .bar'); if (bar) { const k = s.total ? s.done / s.total : 0; bar.ariaValueNow = Math.round(k * 100); bar.firstChild.style.scale = `${k} 1`; $('#kept .far').textContent = s.total ? `${SIZE(s.done)} of ${SIZE(s.total)}` : 'Starting...'; }
  for (const m of maps) if (mine(m) && !here(m)) $(`[data-drop="${m}"]`).previousSibling.textContent = s.busy ? Math.floor(g(m)[0] / g(m)[1] * 100) + '%' : 'Not finished';
  clearTimeout(openKeep.t); openKeep.t = setTimeout(drawKept, s.busy ? 500 : 2500);
}
/* the two ways to have the site as an app, for those who don't have it as one */
async function drawApps() {
  const box = $('#apps'), android = /Android/.test(navigator.userAgent), apple = /iPhone|iPad/.test(navigator.userAgent) || /Macintosh/.test(navigator.userAgent) && navigator.maxTouchPoints > 1; if (!box) return;
  const v = Offline.app || android ? await Offline[Offline.app ? 'later' : 'newest']().catch(() => 0) : 0; if (!box.isConnected) return;
  box.innerHTML = Offline.app ? v ? `<h3>A newer app is out</h3><button class="btn" data-update="${v}">Update the app</button>` : ''
    : Offline.installed ? '' : `${android && v ? `<h3>Android app</h3><p>Goes on saving while it is closed, and keeps its maps when you clear the browser. Needs Android 13 or later.</p><a class="btn" href="${MEDIA}../app/cs2-guide-${v}.apk">Download the app</a>` : ''}
    ${Offline.offer ? `<h3>${android ? 'Or as a web app' : 'As an app'}</h3><p>Opens in its own window, and shares what you saved here.</p><button class="btn" data-install>Install</button>` : apple ? '<h3>On your home screen</h3><p>Open the Share menu and choose Add to Home Screen. Save the maps from there, because it has its own storage.</p>' : ''}`;
}
if (KEEPS) {
  addEventListener('offer', () => keep.open && drawApps());
  keep.addEventListener('close', () => clearTimeout(openKeep.t));
  keep.addEventListener('click', async ev => {
    const c = s => ev.target.closest(s); let e;
    if (ev.target === keep || c('[data-x]')) return keep.close();
    if ((e = c('[data-save]'))) await Offline.want(e.dataset.save.split(',')).catch(() => toast('This browser would not save the maps'));
    else if ((e = c('[data-drop]'))) { e.disabled = true; await Offline.drop([e.dataset.drop]); }
    else if (c('[data-quit]')) await Offline.quit();
    else if (c('[data-install]')) { if (await Offline.install()) c('[data-install]').textContent = 'Installed'; return; }
    else if ((e = c('[data-update]'))) { e.disabled = true; e.textContent = 'Updating...'; await Offline.update(+e.dataset.update).catch(() => toast('The update did not work')); e.disabled = false; e.textContent = 'Update the app'; return; }
    else return;
    drawKept();
  });
  // what is new comes once the map is drawn and nobody waits for anything
  addEventListener('load', () => setTimeout(() => Offline.sync(), 8000));
}
function toast(t) { const e = $('#toast'); e.textContent = t; e.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('on'), 2200); }
async function copy() {
  const c = $('#cmd'); let ok = false;
  try { await navigator.clipboard.writeText(c.textContent); ok = true; }
  catch { const r = document.createRange(), s = getSelection(); r.selectNodeContents(c); s.removeAllRanges(); s.addRange(r); ok = document.execCommand('copy'); }
  toast(ok ? 'Command copied' : 'Press Ctrl+C to copy the selected command');
}
/* one click into the game, through the local helper */
async function play(id) {
  const l = LU(id), s = spotOf(l), say = (t, busy) => { const n = $('#play'), b = $('[data-play]'); if (n && b && st.id === id) { n.textContent = t; b.disabled = !!busy; } };
  const run = play.run = {}; say('Checking CS2', true);
  try {
    const r = await fetch('/api/play', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id, map:st.map, side:st.side, type:l.type, x:s[0], y:s[1], z:s[2], floor:startOf(l)[2], pitch:l.pitch, yaw:l.yaw})});
    if (!r.ok) throw 0;
    for (;;) { await new Promise(k => setTimeout(k, 700)); if (play.run !== run) return say(PLAY_NOTE);
      const q = await (await fetch('/api/status')).json(); if (q.id !== id) return say(PLAY_NOTE);
      say(q.msg + (q.state === 'busy' ? '...' : ''), q.state === 'busy'); if (q.state !== 'busy') return; }
  } catch { say('The helper is not running. Start it with Start CS2 Guide.cmd, then click again.'); }
}

/* ---- input ---- */
const FRESH = {pos:null, hold:null, place:null, id:null, type:'all', q:'', spawn:false, block:false};
// from the map: with a lineup open, another place opens its only lineup, or its list when there are more
function openPlace(k) {
  if (!st.id) return go({place:k === st.place ? null : k}, {focus:false}); if (k === slug(LU(st.id).place)) return;
  const ls = places().find(g => g.key === k)?.ls || []; go({place:k, id:ls.length === 1 ? ls[0].id : null}, {focus:false});
}
const closeLineup = () => go({id:null});
// one step out: from a lineup to the list it came from, from a place or position to the whole map
function stepOut(how) { if (st.id) go({id:null}, how); else if (st.place) go({place:null}, how); else if (spotOpen()) go({pos:null, hold:null}, how); }
// A click on the bare map steps out too, but not the second half of a double click that just opened or closed something. A tap is told later, once it can't become a double tap.
// On a phone you keep looking at the map: it is below the steps of a lineup, and at the top everywhere else
function missed(by) { if (performance.now() - (go.at ?? 0) > (by === 'touch' ? 650 : 400)) stepOut({onMap:true, focus:!narrow.matches}); }
function pickSpawn(svg, hit, ev) { // the nearest spot to the tap, or the one that has the keyboard
  let k = hit ? +hit.dataset.sp : 0;
  if (ev.detail) { const p = new DOMPoint(ev.clientX, ev.clientY).matrixTransform(svg.getScreenCTM().inverse()), {P} = spawnBox(); k = P.map(([x, y], i) => [Math.hypot(x - p.x, y - p.y), i + 1]).sort((a, b) => a[0] - b[0])[0][1]; }
  if (!k) return; go({spawn:k === st.spawn ? true : k, place:null}, {push:false, focus:false}); $(`[data-sp="${k}"]`)?.focus({preventScroll:true});
}
document.addEventListener('click', ev => {
  const c = s => ev.target.closest?.(s); let e;
  if (ev.target === about) return about.close();
  if (pic.open && (ev.target === pic || c('#pic .shot') && !ev.target.controls)) return pic.swiped || leavePic();
  if (c('.skip')) { ev.preventDefault(); slab.querySelector('h1')?.focus(); }
  else if ((e = c('[data-m]'))) e.dataset.m !== st.map && go({...FRESH, map:e.dataset.m}, {focus:false});
  else if ((e = c('[data-side]'))) go({...FRESH, side:e.dataset.side}, {focus:false}), $(`[data-side=${st.side}]`).focus();
  else if ((e = c('[data-view]'))) go({...FRESH, view:e.dataset.view}, {focus:false}), $(`[data-view=${st.view}]`).focus();
  else if ((e = c('[data-cam]'))) { st.cam = e.dataset.cam; scene.setView(st.cam); outline(); drawTools(); $(`[data-cam="${st.cam}"]`).focus(); }
  else if ((e = c('[data-callouts]'))) { st.callouts = !st.callouts; try { localStorage.setItem('callouts', st.callouts ? 'on' : 'off'); } catch {} drawMap(); e.setAttribute('aria-pressed', st.callouts); }
  else if ((e = c('[data-level]'))) { st.level = e.dataset.level; if (!st.id && !st.place && !spotOpen()) st.want = st.level; drawMap(); drawTools(); $(`[data-level=${st.level}]`).focus(); }
  else if (c('[data-turning]')) { turning = !turning; try { localStorage.setItem('turning', turning ? 'on' : 'off'); } catch {} scene.setFacing(facing()); outline(); drawTools(); $('[data-turning]').focus(); }
  else if ((e = c('[data-zoom]'))) flat ? flatZoom(+e.dataset.zoom) : scene.zoom(+e.dataset.zoom);
  else if (c('[data-try3d]')) { try { for (const k of [NO3D, 'stored-light-refused', 'live-light-refused']) localStorage.removeItem(k); } catch {} location.reload(); }
  else if (c('[data-reset]')) flat ? flatZoom(0) : scene.reset();
  else if ((e = c('[data-theme-to]'))) { setLook(st.side, mode() === 'light' ? 'dark' : 'light'); e.textContent = other(); try { localStorage.setItem('theme', mode()); } catch {} }
  else if ((e = c('button[data-sight]'))) setSight(e.dataset.sight);
  else if (c('[data-replay]')) scene.replay();
  else if ((e = c('[data-type]'))) { go({type:e.dataset.type}, {push:false, focus:false}); $(`[data-type=${st.type}]`)?.focus({preventScroll:true}); }
  else if ((e = c('.spawns svg'))) pickSpawn(e, c('[data-sp]'), ev);
  else if (c('[data-spawn]')) { go({spawn:!st.spawn, place:null}); $('[data-spawn]').focus(); }
  else if (c('[data-block]')) { go({block:!st.block, place:null}); $('[data-block]').focus(); }
  else if (c('[data-all]')) go({q:'', spawn:false, block:false, type:'all'}, {focus:false}), $('.sh h1')?.focus();
  else if ((e = c('[data-jump]'))) { const [map, side, buy] = e.dataset.jump.split('/'); go({map, side, buy, place:null, id:null}, {focus:false}); $('#q').focus(); }
  else if (c('[data-wipe]')) { $('#q').value = st.q = ''; refind(); $('#q').focus(); }
  else if (c('[data-clear]')) { go({q:'', type:'all', spawn:false, block:false}); $('#q').focus(); }
  else if (c('[data-close]')) closeLineup();
  else if ((e = c('[data-pic]'))) openPic(e.dataset.pic.split('|'), e.dataset.cap.split('|'), +e.dataset.at || 0);
  else if ((e = c('[data-show]'))) openPic(pic.list, pic.caps, +e.dataset.show);
  else if (c('#pic [data-x]')) leavePic();
  else if (c('[data-keep]')) openKeep();
  else if (c('#keep')) return;
  else if (c('[data-x]')) about.close();
  else if (c('[data-about]')) openAbout();
  else if (c('[data-copy]')) copy();
  else if (c('[data-play]')) play(st.id);
  else if ((e = c('[data-pos]'))) go({pos:null, hold:null, id:null, type:'all'});
  else if ((e = c('[data-buy]'))) setBuy(e.dataset.buy);
  else if ((e = c('[data-paint]'))) { paint = e.dataset.paint; drawSlab(); drawMap(); $(`[data-paint=${paint}]`).focus({preventScroll:true}); }
  else if ((e = c('[data-by]'))) { st.by = e.dataset.by; drawSlab(); drawMap(); $(`[data-by=${st.by}]`).focus({preventScroll:true}); }
  else if ((e = c('[data-hold]'))) go({hold:+e.dataset.hold, id:null, type:'all'});
  else if ((e = c('[data-p]'))) go({pos:+e.dataset.p, id:null, type:'all'});
  else if (st.id && (e = c('#flat [data-place]'))) openPlace(e.dataset.place);
  else if ((e = c('[data-place]'))) { const k = e.dataset.place || null; go({place:k === st.place ? null : k, id:null}); }
  else if ((e = c('[data-l]'))) go({id:e.dataset.l});
  else if (c('.mark')) { ev.preventDefault(); go({...FRESH, map:'mirage', side:'t', view:'positions', buy:'full'}, {focus:false}); scrollTo(0, 0); }
});
document.addEventListener('input', ev => { if (ev.target.id === 'q') { st.q = ev.target.value; st.place = null; clearTimeout(refind.t); refind.t = setTimeout(refind, 90); } });
document.addEventListener('mouseover', ev => { const e = ev.target.closest?.('.row,.nade'), g = ev.target.closest?.('.group')?.dataset.g; if (e) setHot(e.dataset.l, g); else if ((st.hot || st.over || g) && ev.target.closest?.('#slab')) setHot(null, g); });
document.addEventListener('focusin', ev => { const g = ev.target.closest?.('.group')?.dataset.g; if (ev.target.matches?.('.row:focus-visible')) setHot(ev.target.dataset.l, g); else if (g && ev.target.matches(':focus-visible')) setHot(null, g); });
// read where the list is right here, while the page is laid out: a frame later the map has moved its markers, and asking would lay it all out again.
// The name waits until a place has stayed for a moment, since each new name redraws the map, and in a quick swipe nobody could read them
// On a touch screen it waits until the scrolling is over, also between two swipes: a new name redraws the map, and in the middle of it all that made the list stutter on a tablet.
document.addEventListener('scroll', () => { if (touch.matches) { clearTimeout(nameSpot.f); nameSpot.f = setTimeout(nameSpot, 350); return; } const at = scene && !flat ? spot() : nameSpot.next; if (at === nameSpot.next) return; nameSpot.next = at; clearTimeout(nameSpot.f); nameSpot.f = setTimeout(nameSpot, 90); }, {passive:true, capture:true});
slab.addEventListener('mouseleave', () => setHot(null));
document.addEventListener('keydown', ev => {
  if (pic.open && ev.target.tagName !== 'VIDEO' && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) { const n = pic.list.length; return openPic(pic.list, pic.caps, (pic.at + (ev.key === 'ArrowRight' ? 1 : n - 1)) % n); }
  if (pic.open || about.open || keep.open || ev.ctrlKey || ev.metaKey || ev.altKey) return;
  const typing = ev.target.tagName === 'INPUT';
  if (ev.key === '/' && !typing) { ev.preventDefault(); if (!$('#q')) go({...FRESH, view:'lineups'}, {focus:false}); $('#q').focus(); $('#q').select(); }
  else if (ev.key === 'Escape') {
    if (!st.id && typing && st.q) { ev.target.value = st.q = ''; refind(); }
    else stepOut();
  }
  else if (st.id && !typing && (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight')) $$('.step [data-l]')[ev.key === 'ArrowRight' ? 1 : 0]?.click();
  else if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.closest?.('.pin,.sp')) { ev.preventDefault(); ev.target.closest('.pin,.sp').dispatchEvent(new MouseEvent('click', {bubbles:true})); }
});
addEventListener('popstate', ev => { const was = pic.open || pic.leaving; pic.leaving = false; if (pic.open) pic.close(); if (!was) read(ev); });
const refit = () => { fit(); if (flat) return drawFlat(); scene?.resize(); scene?.setPads(pads()); if ($('#still').classList.contains('on')) showStill(st.map); };
addEventListener('resize', refit); narrow.addEventListener('change', refit); // Safari says the page became narrow or wide only after the resize

/* ---- start ---- */
try {
  if (tried) throw Error(tried);
  scene = Maquette.create({canvas:$('#scene'), labels:$('#labels'), reducedMotion:still.matches, theme:look()}); try { scene.sunny ? localStorage.setItem('sunny', 1) : localStorage.removeItem('sunny'); } catch {} // index.html then leaves out a file only stored light needs
  scene.on('pick', e => { if (!e) return;
    if (e.kind === 'place') openPlace(e.key);
    else if (e.kind === 'hold') go({hold:+e.key.slice(1), id:null, type:'all'});
    else if (e.kind === 'position') go({pos:+e.key, id:null, type:'all'});
    else go({id:e.key}); });
  scene.expect(() => lookFor(st.map, root.dataset.sun === 't' ? 'ct' : 't', mode())); scene.on('blind', goFlat); scene.on('miss', missed); scene.on('view', calloutAt.again);
  scene.on('hover', e => { setHot(e?.kind === 'throw' ? e.key : null); });
} catch (e) { console.warn('3D is not available, showing the flat radar.', e); flat = true; showStill(null); }
if (window.Maquette) flatTouch();
read();
document.fonts?.ready.then(fit);
document.documentElement.classList.add('ready');
