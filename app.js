'use strict';
const D = window.OPENING_BOOK, $ = s => document.querySelector(s);
const NAME = {de_ancient:'Ancient',de_anubis:'Anubis',de_cache:'Cache',de_dust2:'Dust II',de_inferno:'Inferno',de_mirage:'Mirage',de_nuke:'Nuke',de_overpass:'Overpass',de_train:'Train',de_vertigo:'Vertigo'};
const POOL = ['de_mirage','de_dust2','de_inferno','de_nuke','de_ancient','de_anubis','de_cache'], OLD = ['de_overpass','de_train','de_vertigo'];
const TYPES = {smoke:'Smoke',molotov:'Molotov',flash:'Flash',he:'HE'}, SIDE = {ct:'CT',t:'T'};
const st = {map:'de_mirage', side:'t', pos:0, type:'all', level:'upper', hot:null};
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const pct = v => Math.round(v * 100) + '%', pm = v => '±' + Math.max(1, Math.round(v * 100));
const M = () => D.maps[st.map], S = () => M().sides[st.side], P = () => S().pos[st.pos], LU = id => M().lineups.find(l => l.id === id);
const short = m => m.slice(3), img = f => `img/${short(st.map)}/${f}.webp`;
const px = (x, y) => { const o = M().ov; return [(x - o.x) / o.s, (o.y - y) / o.s]; };
const isLow = z => M().ov.low != null && z < M().ov.low;
const typesHere = () => P().lineups.filter(l => st.type === 'all' || LU(l.id).type === st.type);
const clock = s => { const r = Math.max(0, 115 - Math.round(s)); return `${Math.floor(r / 60)}:${String(r % 60).padStart(2, '0')}`; };

/* ---- how to throw it, in words ---- */
const BTN = {left:'Left click', right:'Right click', both:'Left + right click together'};
function technique(l) {
  const b = BTN[l.btn], run = l.move !== 'stand', d = l.dir || 'forward';
  if (l.jump && run) return `${l.move === 'run' ? 'Run' : 'Walk'} ${d}, jump throw`;
  if (l.jump) return l.btn === 'left' ? 'Jump throw' : `Jump throw, ${b.toLowerCase()}`;
  if (run) return `${l.move === 'run' ? 'Run' : 'Walk'} ${d}, ${b.toLowerCase()}`;
  return (l.crouch ? 'Crouch, ' + b.toLowerCase() : b);
}
const startOf = l => l.runup && Math.hypot(l.runup[0] - l.stand[0], l.runup[1] - l.stand[1]) < 260 ? l.runup : l.stand;
// the one-click button needs the helper in helper/, which serves the site on localhost
const LOCAL = location.protocol === 'http:' && location.hostname === 'localhost', PLAY_NOTE = 'Starts CS2 if it is closed, loads the map and puts you on the spot with the grenade.';
// where to teleport: a spot the game accepted (spots.js), or just above the floor. Pros press against walls, and rounding can put you inside one.
const spotOf = l => { const s = startOf(l), t = (window.SPOTS || {})[l.id]; return t && Math.hypot(t[0] - s[0], t[1] - s[1]) < 9 && Math.abs(t[2] - s[2]) < 45 ? t : [s[0], s[1], s[2] + 1]; };
const command = l => { const s = spotOf(l); return `setpos ${s.map(v => v.toFixed(2)).join(' ')}; setang ${l.pitch.toFixed(2)} ${l.yaw.toFixed(2)} 0`; };
const quality = l => l.players >= 5 && l.spread <= 30 ? 'Exact' : l.players >= 3 && l.spread <= 60 ? 'Repeatable' : 'Rough';
const QTXT = {Exact:'many pros use this same spot and aim, and it lands in the same place', Repeatable:'several pros throw it nearly this way', Rough:'pros vary this one, so expect to adjust it'};
const edge = l => Math.abs(l.lift) > l.ci ? (l.lift > 0 ? 'above usual' : 'below usual') : 'no clear edge';

/* ---- radar ---- */
// drawn extent of each radar image (left, right, top, bottom), so the crop never cuts the map
const BOX = {ancient:[127,872,77,936], anubis:[153,885,27,985], cache:[31,965,176,875], dust2:[54,973,15,1004], inferno:[70,971,66,948], mirage:[78,988,95,927], nuke:[0,1023,0,1023], overpass:[163,934,20,1023], train:[29,1005,69,955], vertigo:[128,817,145,865]};
function viewBox() {
  const [a, b, c, d] = BOX[short(st.map)], w = Math.min(1024, Math.max(b - a, d - c) + 40);
  const at = m => Math.max(0, Math.min(1024 - w, m - w / 2));
  return [at((a + b) / 2), at((c + d) / 2), w, w];
}
const line = l => { let s = ''; for (let i = 0; i < l.path.length; i += 3) { const [x, y] = px(l.path[i], l.path[i + 1]); s += `${i ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`; } return s; };
const NADE = (l, k = 1) => { const [x, y] = px(l.land[0], l.land[1]), r = {smoke:144, molotov:110, flash:50, he:60}[l.type] / M().ov.s;
  return `<circle class="${l.type}" cx="${x}" cy="${y}" r="${Math.max(r * (l.type === 'smoke' ? 1 : .8), 10 * k)}" fill="currentColor" fill-opacity=".26" stroke-width="${2 * k}"/>`; };
function radarSVG() {
  const vb = viewBox(), low = st.level === 'lower', k = vb[2] / 1024;
  let g = '';
  typesHere().forEach(q => { const l = LU(q.id), s = px(l.stand[0], l.stand[1]);
    g += `<g class="nade ${st.hot ? (st.hot === l.id ? 'hot' : 'dim') : ''}" data-l="${l.id}"><title>${esc(l.name)}</title><path class="hit" d="${line(l)}"/><path class="arc ${l.type}" d="${line(l)}"/>${NADE(l)}<circle class="from ${l.type}" cx="${s[0]}" cy="${s[1]}" r="6"/></g>`; });
  S().pos.forEach((p, i) => { const [x, y] = px(p.x, p.y), away = M().ov.low != null && isLow(p.z) !== low;
    g += `<g class="pin ${i === st.pos ? 'on' : ''} ${away ? 'away' : ''}" data-p="${i}" tabindex="0" role="button" aria-label="Position ${i + 1}: ${esc(p.name)}" transform="translate(${x} ${y}) scale(${Math.max(.78, k)})"><title>${esc(p.name)}</title><circle r="26" fill="transparent"/><circle class="b" r="18"/><text y="1">${i + 1}</text></g>`; });
  return `<svg viewBox="${vb.join(' ')}" role="group" aria-label="${NAME[st.map]} radar"><image href="assets/${short(st.map)}-${low ? 'lower' : 'radar'}.png" width="1024" height="1024"/>${g}</svg>`;
}
function drawRadar() { $('#radar').innerHTML = radarSVG(); }
function setHot(id) { st.hot = id; document.querySelectorAll('.nade').forEach(n => { n.classList.toggle('hot', n.dataset.l === id); n.classList.toggle('dim', !!id && n.dataset.l !== id); });
  document.querySelectorAll('.card').forEach(c => c.classList.toggle('hot', c.dataset.l === id)); }

/* ---- panels ---- */
function drawNav() {
  const b = m => `<button data-m="${m}" aria-pressed="${m === st.map}"><img src="assets/${short(m)}.svg" alt="">${NAME[m]}</button>`;
  $('#maps').innerHTML = POOL.map(b).join('') + '<span class="old">Out of the pool</span>' + OLD.map(b).join('');
  $('#sides').innerHTML = ['ct','t'].map(s => `<button data-s="${s}" aria-pressed="${s === st.side}">${SIDE[s]} side</button>`).join('');
  const lv = $('#levels'); lv.hidden = M().ov.low == null;
  lv.innerHTML = ['upper','lower'].map(s => `<button data-v="${s}" aria-pressed="${s === st.level}">${s === 'upper' ? 'Upper' : 'Lower'}</button>`).join('');
  document.body.dataset.side = st.side;
  $('#sample').textContent = `${M().games} pro games from ${M().events} S-tier events, ${M().first} to ${M().last}. Positions use ${S().rounds.toLocaleString('en')} full-buy rounds that were still 5v5 at 20 seconds.`;
}
function drawPositions() {
  const s = S();
  $('#positions').innerHTML = `<h2>${NAME[st.map]}, ${SIDE[st.side]} side: where to be 20 seconds in</h2>
  <p class="lead">Ranked from pro rounds. ${SIDE[st.side]} sides win ${pct(s.base)} of these rounds overall.</p>
  <div class="head"><span></span><span>Position</span><span>Rounds used</span><span>Rounds won</span><span>K/D</span></div>
  <div class="rows">${s.pos.map((p, i) => `<button class="row" data-p="${i}" aria-pressed="${i === st.pos}"><span class="n">${i + 1}</span><span><span class="nm">${esc(p.name)}</span><span class="ds">${esc(p.role)}</span></span><span class="v">${pct(p.pick)}</span><span class="v">${pct(p.win)}</span><span class="v">${p.kd.toFixed(2)}</span></button>`).join('')}</div>`;
}
function cardHTML(q) { const l = LU(q.id);
  return `<button class="card" data-l="${l.id}"><span class="aim"><img loading="lazy" src="${img(l.id + '-aim')}" alt="Aim point for ${esc(l.name)}"></span><span class="t"><span class="nm"><i class="ic ${l.type}"></i>${esc(l.name)}</span><span class="how">${esc(technique(l))}</span><span class="st">Thrown in ${pct(q.share)} of rounds, usually by ${clock(q.t)} on the clock</span></span></button>`; }
function drawDetail() {
  const p = P(), has = t => p.lineups.some(l => LU(l.id).type === t), op = p.ok + p.od;
  if (st.type !== 'all' && !has(st.type)) st.type = 'all';
  $('#detail').innerHTML = `<section class="pos"><h2>${st.pos + 1}. ${esc(p.name)}</h2><p class="lead">${esc(p.role)}</p>
  <div class="shots"><figure><img src="${img(`pos-${st.side}-${p.c}-stand`)}" alt="Where to stand at ${esc(p.name)}"><figcaption>The most common spot</figcaption></figure>
  <figure><img src="${img(`pos-${st.side}-${p.c}-view`)}" alt="View from ${esc(p.name)}"><figcaption>${p.yaw == null ? 'View from the spot' : 'Facing where most kills from here happen'}</figcaption></figure></div>
  <ul class="facts"><li><b>${pct(p.win)} ${pm(p.ci)}</b> rounds won (${pct(S().base)} is average)</li><li><b>${pct(p.surv)}</b> survive the round</li>${op >= 20 ? `<li><b>${pct(p.ok / op)}</b> of opening duels won</li>` : ''}<li><b>${p.n.toLocaleString('en')}</b> rounds in the sample</li></ul>
  <div class="lh"><h3>Best lineups from here</h3><div class="filt" role="group" aria-label="Grenade type"><button data-t="all" aria-pressed="${st.type === 'all'}">All</button>${Object.entries(TYPES).map(([k, v]) => `<button data-t="${k}" aria-pressed="${st.type === k}" ${has(k) ? '' : 'disabled'}><i class="ic ${k}"></i>${v}</button>`).join('')}</div></div>
  ${p.lineups.length ? `<div class="cards">${typesHere().map(cardHTML).join('')}</div>` : '<p class="lead">Not enough repeated throws from here to recommend a lineup.</p>'}</section>`;
}
function drawMethod() {
  $('#method').innerHTML = `<h2>How this is worked out</h2><div class="g">
  <div><h3>Where the data comes from</h3><p>${D.totals.games.toLocaleString('en')} professional games from S-tier events, from the CS2 S-Tier Demos dataset. Current maps use 2026 games up to November (Cache since its July return). Overpass, Train and Vertigo use the last seasons they were played, so they may have changed since.</p></div>
  <div><h3>How positions are ranked</h3><p>Player locations 20 seconds into full-buy rounds, grouped by spot. The order blends how often pros use it (40%), rounds won (35%, pulled toward average when the sample is small) and kills per death (25%).</p></div>
  <div><h3>How lineups are ranked</h3><p>How often players from that position throw it (50%), rounds won when they do (25%), and how many different pros repeat the same spot and aim (25%). The aim shown is a real throw from a match. "Thrown in" counts rounds where someone started here and that grenade landed at that spot within 75 seconds, from any aim.</p></div>
  <div><h3>What the numbers can't tell you</h3><p>Most win rate gaps are smaller than their margin of error, so treat them as a hint. Good teams also pick good spots, so a high win rate doesn't prove the spot caused it. Names and aim tips were written by AI from the pictures and coordinates, and the lineups haven't been tested in the game. Later map updates can break a lineup.</p></div>
  <div><h3>Practise a lineup</h3><p>On your own PC, open the site with <code>Start Opening Book.cmd</code> and press Open in CS2 on any lineup. That copy of CS2 is for local play only, so restart the game before you queue online.</p><p>By hand: start a private match on the map and open the console. Type <code>exec practice</code> once, then paste a lineup's command.<br><code>nades</code> gives you grenades, <code>again</code> rethrows the last one, <code>clearnades</code> removes smoke and fire, and <code>noclip</code> lets you fly.<br>On another PC, copy <a href="practice.cfg" download>practice.cfg</a> into CS2's <code>game/csgo/cfg</code> folder first.</p></div>
  <div><h3>About the pictures</h3><p>Rendered from the map files in your CS2 install, so lighting and sky differ from the game. The green cross marks the exact aim. Match data: weyoung-open-lab/cs2-s-tier-demos. Not affiliated with Valve, HLTV or any team. Non-commercial, research use only.</p></div></div>`;
}
/* ---- lineup dialog ---- */
function cropSVG(l) { const a = px(...startOf(l)), b = px(l.land[0], l.land[1]), w = Math.min(1024, Math.max(230, Math.abs(a[0] - b[0]) + 130, Math.abs(a[1] - b[1]) + 130)), x = (a[0] + b[0]) / 2 - w / 2, y = (a[1] + b[1]) / 2 - w / 2, k = w / 420;
  return `<svg viewBox="${x} ${y} ${w} ${w}" role="img" aria-label="Flight path"><image href="assets/${short(st.map)}-${isLow(l.land[2]) ? 'lower' : 'radar'}.png" width="1024" height="1024"/><path class="arc ${l.type}" style="opacity:1;stroke-width:${3 * k}" d="${line(l)}"/>${NADE(l, k)}<circle class="from ${l.type}" cx="${a[0]}" cy="${a[1]}" r="${7 * k}" style="stroke-width:${3 * k}"/></svg>`; }
function openLineup(id, push = true) {
  const l = LU(id), q = P().lineups.find(x => x.id === id); if (!l || !q) return;
  const list = typesHere().map(x => x.id), at = list.indexOf(id), dlg = $('#dlg'), ql = quality(l), e = l.ex;
  const mv = l.move === 'stand' ? (l.crouch ? 'Hold crouch the whole time.' : 'Stand still before you throw.') : `Start here, then ${l.move} ${l.dir || 'forward'} as you throw.`;
  dlg.dataset.id = id;
  dlg.innerHTML = `<div class="dh"><i class="ic ${l.type}"></i><h2 id="dlg-title">${esc(l.name)}</h2>${list.length > 1 ? `<button class="btn" data-go="${list[(at + list.length - 1) % list.length]}">Previous</button><button class="btn" data-go="${list[(at + 1) % list.length]}">Next</button>` : ''}<button class="btn" data-x>Close</button></div>
  <div class="db"><div class="big"><figure><span class="aim"><img src="${img(id + '-aim')}" alt="First-person aim view"></span><figcaption>Your view. Put the crosshair on the green cross.</figcaption></figure>
  <div class="two"><figure><img src="${img(id + '-stand')}" alt="Where to stand"><figcaption>Stand on the white ring</figcaption></figure><figure><span class="aim"><img src="${img(id + '-zoom')}" alt="Aim point, zoomed in"></span><figcaption>Aim point, zoomed in</figcaption></figure></div></div>
  <div><ol class="steps"><li><div><b>${esc(l.where)}</b><span>${mv}</span></div></li><li><div><b>${esc(l.aim)}</b><span>Pitch ${l.pitch.toFixed(1)}, yaw ${l.yaw.toFixed(1)}</span></div></li><li><div><b>${esc(technique(l))}</b><span>Lands after ${l.fly.toFixed(1)} seconds</span></div></li></ol>
  <code class="cmd" id="cmd">${command(l)}</code>${LOCAL ? '<button class="btn main" data-play>Open in CS2</button> <button class="btn" data-copy>Copy command</button>' : '<button class="btn main" data-copy>Copy command</button>'}<p class="note" id="play" role="status">${LOCAL ? PLAY_NOTE : 'Type exec practice in a private match first, then paste this.' + (location.protocol === 'file:' ? ' For a one-click button, open the site with Start Opening Book.cmd.' : '')}</p>
  <p style="margin-top:16px">${esc(l.why)}</p>
  <div class="crop" style="margin-top:16px">${cropSVG(l)}</div>
  <dl><dt>Thrown from this position</dt><dd>${pct(q.share)} of rounds (${q.uses} times)</dd><dt>Usual time</dt><dd>${clock(q.t25)} to ${clock(q.t75)}</dd><dt>Rounds won when thrown</dt><dd>${pct(q.win)} ${pm(q.ci)}, ${edge(q)}</dd><dt>Same spot and aim</dt><dd>${l.players} pros, ${l.repeat} throws</dd><dt>Consistency</dt><dd>${ql}</dd>${e.teams ? `<dt>This throw</dt><dd>${esc(e.player || 'Unknown')}, ${esc(e.teams[0])} vs ${esc(e.teams[1])}, ${esc(e.event)}</dd>` : ''}</dl><p class="note">${ql}: ${QTXT[ql]}.</p></div></div>`;
  if (!dlg.open) dlg.showModal(); dlg.scrollTop = 0; setHot(id); if (push) hash(id);
}
/* ---- state ---- */
function hash(id) { history.replaceState(null, '', `#${short(st.map)}/${st.side}/${st.pos + 1}${id ? '/' + id : ''}`); }
function read() { const [m, s, p, l] = location.hash.slice(1).split('/'); if (D.maps['de_' + m]) st.map = 'de_' + m; if (SIDE[s]) st.side = s; st.pos = Math.min(Math.max(0, (+p || 1) - 1), S().pos.length - 1); level(); draw(); if (l) openLineup(l, false); }
function level() { st.level = isLow(P().z) ? 'lower' : 'upper'; }
function draw() { st.hot = null; drawNav(); drawRadar(); drawPositions(); drawDetail(); document.title = `${NAME[st.map]} ${SIDE[st.side]}: Opening Book`; }
function pickPos(i) { st.pos = i; st.type = 'all'; level(); draw(); hash(); }
function toast(t) { const e = $('#toast'); e.textContent = t; e.classList.add('on'); clearTimeout(toast.t); toast.t = setTimeout(() => e.classList.remove('on'), 1800); }
async function copy() { const t = $('#cmd').textContent; let ok = false; try { await navigator.clipboard.writeText(t); ok = true; } catch { const r = document.createRange(); r.selectNodeContents($('#cmd')); const s = getSelection(); s.removeAllRanges(); s.addRange(r); ok = document.execCommand('copy'); } toast(ok ? 'Command copied' : 'Press Ctrl+C to copy the selected command'); }

/* ---- one click into the game ---- */
async function play(id) {
  const l = LU(id), s = spotOf(l), say = (t, busy) => { const n = $('#play'), b = $('[data-play]'); if (n && b && $('#dlg').dataset.id === id) { n.textContent = t; b.disabled = !!busy; } };
  const run = play.run = {}; say('Checking CS2', true);
  try {
    const r = await fetch('/api/play', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id, map:short(st.map), side:st.side, type:l.type, x:s[0], y:s[1], z:s[2], floor:startOf(l)[2], pitch:l.pitch, yaw:l.yaw})});
    if (!r.ok) throw 0;
    for (;;) { await new Promise(k => setTimeout(k, 700)); if (play.run !== run) return say(PLAY_NOTE);
      const q = await (await fetch('/api/status')).json(); if (q.id !== id) return say(PLAY_NOTE);
      say(q.msg + (q.state === 'busy' ? '...' : ''), q.state === 'busy'); if (q.state !== 'busy') return; }
  } catch { say('The helper is not running. Start it with Start Opening Book.cmd, then click again.'); }
}

document.addEventListener('click', ev => {
  const t = ev.target, c = s => t.closest(s); let e;
  if (t.id === 'dlg') return $('#dlg').close();
  if ((e = c('[data-m]'))) { st.map = e.dataset.m; pickPos(0); }
  else if ((e = c('[data-s]'))) { st.side = e.dataset.s; pickPos(0); }
  else if ((e = c('[data-v]'))) { st.level = e.dataset.v; drawNav(); drawRadar(); }
  else if ((e = c('[data-t]'))) { st.type = e.dataset.t; drawRadar(); drawDetail(); }
  else if ((e = c('[data-go]'))) openLineup(e.dataset.go);
  else if (c('[data-x]')) $('#dlg').close();
  else if (c('[data-copy]')) copy();
  else if (c('[data-play]')) play($('#dlg').dataset.id);
  else if ((e = c('[data-p]'))) { const row = !!c('.row'); pickPos(+e.dataset.p); document.querySelector(`${row ? '.row' : '.pin'}[data-p="${e.dataset.p}"]`)?.focus({preventScroll:true}); }
  else if ((e = c('[data-l]'))) openLineup(e.dataset.l);
});
document.addEventListener('mouseover', ev => { const e = ev.target.closest?.('.card,.nade'); if ($('#dlg').open) return; const id = e ? e.dataset.l : null; if (id !== st.hot) setHot(id); });
document.addEventListener('keydown', ev => { const dlg = $('#dlg');
  if (dlg.open && (ev.key === 'ArrowRight' || ev.key === 'ArrowLeft')) { const b = dlg.querySelectorAll('[data-go]')[ev.key === 'ArrowRight' ? 1 : 0]; if (b) b.click(); }
  if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.closest?.('.pin')) { ev.preventDefault(); ev.target.closest('.pin').dispatchEvent(new MouseEvent('click', {bubbles:true})); } });
$('#dlg').addEventListener('close', () => { setHot(null); hash(); });
$('.mark').addEventListener('click', e => { e.preventDefault(); Object.assign(st, {map:'de_mirage', side:'t'}); pickPos(0); scrollTo(0, 0); });
addEventListener('hashchange', read);
drawMethod(); read();
