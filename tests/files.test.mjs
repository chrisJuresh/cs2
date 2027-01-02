// What can be checked without a browser: node --test files.test.mjs
import { createHash } from 'node:crypto';
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import vm from 'node:vm'; import { execFileSync } from 'node:child_process';
import { files, listOf, mediaList } from '../offline.mjs';
const ROOT = path.resolve(import.meta.dirname, '..'), read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
const tracked = new Set(execFileSync('git', ['ls-files', '-z', '-c', '-o', '--exclude-standard'], {cwd:ROOT, encoding:'utf8', maxBuffer:1 << 26}).split('\0').filter(Boolean)); // exact capitals, as on the server
const box = {window:{}}; vm.runInNewContext(read('data.js'), box); const D = box.window.OPENING_BOOK, maps = Object.keys(D.maps).map(k => k.replace('de_', ''));
const missing = list => list.filter(f => !tracked.has(f));

const DRAWN = m => ['', '-t', '-ct'].flatMap(turn => ['', '-top'].map(view => `assets/outlines/${m}${view}${turn}.svg`)); // the drawings shown while a map loads
test('a browser asks for newer drawings of the maps every time', () => { // one from before a map got another angle stood beside the new map
  const kept = JSON.parse(read('vercel.json')).headers.filter(h => h.headers.some(x => /max-age=[1-9]/.test(x.value))).map(h => new RegExp(`^${h.source}$`));
  const held = f => kept.some(r => r.test(f)); assert.ok(held('/assets/mirage-radar.png')); assert.ok(!held('/assets/outlines/mirage.svg'));
});
test('every file index.html, lighting.html and their styles name is there', () => {
  const html = [...(read('index.html') + read('lighting.html')).matchAll(/(?:src|href)="(?!#|https?:|data:|\.\/")([^"]+)"/g)].map(m => m[1]), css = [...(read('style.css') + read('lighting.css')).matchAll(/url\(["']?(?!data:|#)([^"')]+)/g)].map(m => m[1]);
  assert.ok(html.length > 3); assert.deepEqual(missing([...html, ...css]), []);
});
test('every map has its model, real light, loading pictures and radar', () => {
  assert.equal(maps.length, 10);
  assert.deepEqual(missing(maps.flatMap(m => [`models/${m}.js`, `models/${m}-light.js`, ...DRAWN(m), `assets/${m}-radar.png`, ...(D.maps['de_' + m].ov.low != null ? [`assets/${m}-lower.png`] : [])])), []);
});
test('walls that stand back from the open area show the real wall, not plain backing', () => {
  for (const m of maps) { const t = read(`models/${m}.js`), b = Buffer.from(t.slice(t.indexOf('="') + 2, t.lastIndexOf('"')), 'base64'), g = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)));
    for (const i of g.scenes[0].nodes) { const level = g.nodes[i], n = level.children.map(c => g.nodes[c]).find(c => c.name === 'detail_3'); assert.ok(n, `${m} ${level.name} has no painted walls: run facing.py, then finish.py`);
      const pic = c => g.materials[g.meshes[c.mesh].primitives[0].material].pbrMetallicRoughness.baseColorTexture?.index, floor = level.children.map(c => g.nodes[c]).find(c => c.name === 'detail_1'); assert.ok(pic(n) != null && pic(n) !== pic(floor), `${m} ${level.name}`); } }
});
test('the maps with water in the game have it, and no others', () => { // Overpass has been dry since November 2024. pipeline/maquette/missing.py compares everything with the game's own files
  const wet = maps.filter(m => { const t = read(`models/${m}.js`), b = Buffer.from(t.slice(t.indexOf('="') + 2, t.lastIndexOf('"')), 'base64'), g = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12))); return g.nodes.some(n => n.name === 'water'); });
  assert.deepEqual(wet.sort(), ['ancient', 'anubis', 'inferno', 'nuke', 'train']);
});
test('every map has its light worked out: sky, bounced light on each level, lamps', () => {
  for (const m of maps) { const b = {window:{}}; vm.runInNewContext(read(`models/${m}-light.js`), b); const l = b.window.MAQUETTE_LIGHT[m], levels = Object.keys(l.sky);
    assert.ok(l.parts.length && l.frame.every(Number.isFinite) && levels.length === (D.maps['de_' + m].ov.low != null ? 2 : 1), m);
    assert.ok(l.bounce && l.bounce.range.length === 4 && l.bounce.range.every(v => Number.isFinite(v) && v >= 0), m + ' has no bounced light: run bounce.py after light.py');
    for (const k of levels) { const v = l.bounce.levels[k]; assert.ok(v && v.up.startsWith('data:image/webp') && v.side.startsWith('data:image/webp') && v.floor[1] >= v.floor[0], `${m} ${k}`); }
    assert.ok(l.glow && (m === 'dust2' || levels.some(k => l.glow[k]?.halo?.length)), m + ' has no shining lamps: run glow.py after light.py'); }        // Dust2's few lamps all hang above the cut or under the floor
});
test('every map has its shade for a sun from anywhere', () => { // for lighting.html
  for (const m of maps) { const b = {window:{}}; vm.runInNewContext(read(`models/${m}-suns.js`), b); const { parts } = b.window.MAQUETTE_SUNS[m]; assert.deepEqual(parts.map(p => p.when).join(), D.maps['de_' + m].ov.low != null ? 'all,lifted' : 'all', m + ': run light.py --every'); }
});
test('every map is laid out flat for tablets, from the model it has now', () => {
  for (const m of maps) { const b = {window:{}}; vm.runInNewContext(read(`models/${m}-unfold.js`), b); const u = b.window.MAQUETTE_UNFOLD?.[m]; assert.ok(u, m + ': run pipeline/maquette/unfold.py'); assert.equal(u.of, createHash('sha256').update(read(`models/${m}.js`).replace(/\r/g, '')).digest('hex').slice(0, 16), m + ' has a new model, so its light has nowhere to go on a tablet: run pipeline/maquette/unfold.py ' + m); }
});
test('a CT and a T stand on every spawn point of every map', () => {
  const b = {window:{}}; vm.runInNewContext(read('models/players.js'), b); const { who, at } = b.window.MAQUETTE_PLAYERS.players; assert.deepEqual(Object.keys(who).sort(), ['ct', 't']); for (const w of Object.values(who)) assert.ok([w.tex, w.ground].every(s => s.startsWith('data:image/webp')), 'no shade on the ground: run players.py and players.mjs'); assert.deepEqual(Object.keys(at).sort(), [...maps].sort());
  for (const m of maps) for (const s of ['ct', 't']) { const all = at[m][s]; assert.ok(all.length >= 5 && all.every(p => p.length === 4 && p.every(Number.isFinite)), `${m} ${s}`); all.forEach((p, i) => all.slice(0, i).forEach(q => assert.ok(Math.hypot(p[0] - q[0], p[1] - q[1]) > 30, `${m} ${s} has two players in one place`))); }
});
test('every map has its callouts, under everything a lineup starts from', () => {
  const b = {window:{}}; vm.runInNewContext(read('callouts.js'), b); const C = b.window.CALLOUTS; assert.deepEqual(Object.keys(C).sort(), [...maps].sort());
  for (const m of maps) { const c = C[m], g = []; for (let i = 0; i < c.runs.length; i += 2) for (let n = c.runs[i + 1]; n--;) g.push(c.runs[i]);
    assert.equal(g.length % c.w, 0, m); assert.ok(c.names.length > 25 && c.names.every(n => /^[A-Z][\w -]*$/.test(n) && n.length < 22), m + ': ' + c.names.join()); assert.equal(new Set(c.spots.map(s => s[0])).size, c.names.length, m + ' has a name that is never written on the map');
    for (const [n, a] of Object.entries(c.also)) assert.ok(c.names.includes(n) && !c.names.includes(a) && a.length < 22, `${m}: ${n} also ${a}`);
    const bare = D.maps['de_' + m].lineups.filter(l => !c.kinds[g[(Math.floor(l.stand[1] / 32) - c.y) * c.w + Math.floor(l.stand[0] / 32) - c.x]]?.length); assert.deepEqual(Array.from(bare, l => l.id), [], m + ' has lineups on nameless ground: run pipeline/callouts.py'); }
});
test('lineups have what the page needs', () => {
  for (const m of maps) { const o = D.maps['de_' + m], ids = new Set(o.lineups.map(l => l.id)); assert.equal(ids.size, o.lineups.length, m + ' has a repeated id');
    for (const l of o.lineups) { assert.ok(['smoke', 'molotov', 'flash', 'he'].includes(l.type) && ['t', 'ct'].includes(l.side), l.id); for (const p of [l.stand, l.land]) assert.ok(p.length === 3 && p.every(Number.isFinite), l.id); assert.ok(l.path.length >= 6 && l.path.length % 3 === 0 && l.path.every(Number.isFinite), l.id + ' path'); }
    for (const s of ['t', 'ct']) for (const p of o.sides[s].pos) for (const l of p.lineups || []) assert.ok(ids.has(typeof l === 'string' ? l : l.id), `${m} ${s} position names a lineup that is not there`); }
});
test('a throw from a spawn names one that is there, and only those are held W from', () => {
  for (const m of maps) { const o = D.maps['de_' + m]; for (const s of ['t', 'ct']) assert.ok(o.spawns?.[s]?.length >= 5 && o.spawns[s].every(p => p.length === 4 && p.every(Number.isFinite)), `${m} ${s} spawns`);
    for (const l of o.lineups) { if (l.spawn) assert.ok(o.spawns[l.side][l.spawn - 1], l.id + ' names a spawn that is not there'); if (l.holdw) assert.ok(l.spawn && l.move !== 'stand', l.id + ' is marked hold W'); if (l.blocks) assert.ok(l.type === 'molotov' && l.why, l.id + ' stops smokes but does not say how'); } }
});
test('positions have the numbers their order is made from', () => {
  for (const m of maps) for (const s of ['t', 'ct']) { const o = D.maps['de_' + m].sides[s]; assert.ok(o.base > 0 && o.pos.length, m + ' ' + s); for (const p of o.pos) assert.ok([p.win, p.kd].every(Number.isFinite) && [p.ci, p.pick, p.n].every(v => v > 0) && Number.isInteger(p.kills) && p.kills >= p.fk, `${m} ${s} ${p.name}`); }
});
test('who plays together is there and agrees both ways', () => {
  for (const m of maps) { const { t, ct } = D.maps['de_' + m].sides, by = new Map(ct.pos.map(p => [p.c, p]));
    for (const p of ct.pos) { assert.ok(p.held > 0 && p.held <= 1 && p.two >= 0 && Array.isArray(p.either), `${m} ct ${p.name}`); for (const c of p.either) assert.ok(by.get(c)?.either.includes(p.c) && by.get(c).held === p.held, `${m} ct ${p.name} with ${c}`); }
    for (const p of t.pos) if (p.n_player >= 15) assert.ok(p.mates?.length === 3 && p.mates.every(v => v >= 0) && Math.abs(p.mates[0] + p.mates[1] + p.mates[2] - 1) < .01, `${m} t ${p.name}`);
    for (const h of D.maps['de_' + m].sides.t.holds.filter(h => h.when === 'wait')) assert.ok(h.mates?.length === 3, `${m} t dot ${h.name}`); }
});
test('a place held often is not called empty', () => { // the share of moments a CT is there used to go to the nearest spot only
  for (const m of maps) for (const p of D.maps['de_' + m].sides.ct.pos) assert.ok(p.used < .3 || p.held >= p.used * .4, `${m} ${p.name} is used in ${p.used} of rounds but covered ${p.held}`);
});
test('a lineup many pros throw is thrown in many rounds', () => { // running jump throws were once counted for the lineup next to them
  for (const m of maps) for (const l of D.maps['de_' + m].lineups) if (l.repeat >= 60) assert.ok(l.uses >= l.repeat * .3, `${l.id}: ${l.repeat} throws, ${l.uses} rounds`);
});
test('every CT spot belongs to one or more of the five players', () => { // what their shares leave is played by the others
  for (const m of maps) { const { t, ct } = D.maps['de_' + m].sides, all = new Set(); assert.equal(t.roles, undefined);
    for (const p of ct.pos) { const r = ct.roles[p.c]; assert.ok(r?.length, `${m} ${p.name}`); if (p.awp) { assert.ok(Array.isArray(p.awp) && p.awp.length < 3 && Math.abs(p.awp.reduce((a, [, s]) => a + s, 0) - 1) < .02, `${m} ${p.name}: who has the AWP`); for (const [j] of p.awp) assert.ok(r.some(q => q[0] === j), `${m} ${p.name}: the colour of who has the AWP is on the ring`); } assert.ok(r.reduce((a, [, s]) => a + s, 0) < 1.03, `${m} ${p.name}`); for (const [j, s] of r) { assert.ok(j >= 0 && j < 5 && (s >= .2 || Array.isArray(p.awp) && p.awp.some(a => a[0] === j)), `${m} ${p.name}`); all.add(j); } }
    assert.equal(all.size, 5, m); }
});
test('every position says how often it is held, by the same rule as the dots', () => {
  for (const m of maps) for (const [s, side] of Object.entries(D.maps['de_' + m].sides)) for (const [b, v] of [['full', side], ...Object.entries(side.buys)]) for (const p of v.pos) assert.ok(p.used >= 0 && p.used <= 1, `${m} ${s} ${b} ${p.c}`);
  const at = n => D.maps.de_mirage.sides.ct.pos.find(p => p.name === n); assert.ok(at('Window').used > .5 && at('Window').pick < .25); // held in most rounds, while the first enemy is often met elsewhere
});
test('the held spots have the same numbers as a position, from the rounds their share counts', () => {
  for (const m of maps) { const o = D.maps['de_' + m], ids = new Set(o.lineups.map(l => l.id)); for (const s of ['t', 'ct']) for (const [b, v] of [['full', o.sides[s]], ...Object.entries(o.sides[s].buys)]) for (const h of v.holds || []) { const at = `${m} ${s} ${b} ${h.name}`;
    assert.ok([h.win, h.base, h.surv, ...h.guns.map(g => g[1])].every(x => x >= 0 && x <= 1) && [h.ci, h.kd, h.t75].every(Number.isFinite) && h.t75 >= h.t25, at); assert.ok(h.of >= 8 && h.n_player > 0 && Number.isInteger(h.kills) && h.kills >= h.fk && h.fd <= h.n_player, at);
    assert.ok(h.lineups.every(l => ids.has(l.id) && l.share > 0 && l.share <= 1), at); if (['early', 'wait'].includes(h.when)) assert.ok(Math.abs(h.of / v.rounds - (h.share ?? h.early)) < .002 && Math.abs(h.base - v.base) < .002, `${at}: ${h.of} of ${v.rounds}, base ${h.base} and ${v.base}`); } }
});
test('the held spots have names and shares, and none sits on a numbered position', () => {
  let all = 0; for (const m of maps) for (const [s, side] of Object.entries(D.maps['de_' + m].sides)) { const names = new Set(); all += side.holds.length;
    for (const h of side.holds) { const share = s === 't' ? h.share : h.when === 'early' ? h.early : h.late; assert.ok(h.name && share > .1 && share <= 1 && (s === 't' ? ['wait', 'A', 'B'] : ['early', 'late']).includes(h.when), `${m} ${s} ${h.name}`); assert.ok(!names.has(h.when + h.name), `${m} ${s} ${h.name} twice`); names.add(h.when + h.name);
      if (s === 'ct') for (const p of side.pos) assert.ok(Math.hypot(h.x - p.x, h.y - p.y, h.z - p.z) > 200, `${m} ${h.name} is ${p.name}`); } }
  assert.ok(all > 100);
});
test('the faint lines join spots that are on that list', () => {
  let all = 0; for (const [m, o] of Object.entries(D.maps)) for (const [s, side] of Object.entries(o.sides)) for (const v of [side, ...Object.values(side.buys)]) { assert.ok(new Set(v.links.map(([a, b]) => [a, b].sort().join())).size <= 6, m); assert.equal(new Set(v.links.map(([a, b]) => a + ' ' + b)).size, v.links.length, m); all += v.links.length;
    for (const [a, b, r] of v.links) { const [p, q] = [a, b].map(c => v.pos.find(p => p.c === c)); assert.ok(p && q && p !== q && r >= .01 && r <= 1, `${m} ${s} ${a}-${b}`); assert.ok(!(p.either || []).includes(b), `${m} ${s} ${p.name} and ${q.name} can't be one or the other and a rotation`); } }
  assert.ok(all > 100, 'hardly any lines');
});
test('every buy has its own numbers for known spots and lineups', () => {
  for (const m of maps) { const o = D.maps['de_' + m], ids = new Set(o.lineups.map(l => l.id)); let any = 0;
    for (const l of o.lineups) for (const [b, v] of Object.entries(l.buy)) assert.ok(['full', 'half', 'eco', 'pistol'].includes(b) && v.length === 3 && v[0] > 0 && v[1] >= 0 && v[1] <= 1, l.id + ' ' + b);
    for (const s of ['t', 'ct']) { const side = o.sides[s], spots = new Map([...side.pos, ...side.extra].map(p => [p.c, p])); assert.equal(spots.size, side.pos.length + side.extra.length, m + ' ' + s + ' has a repeated spot');
      for (const p of side.extra) assert.ok(p.c >= 100 && p.name && p.role && [p.x, p.y, p.z, p.yaw].every(Number.isFinite) && p.sees?.length !== 0, `${m} ${s} ${p.c} needs a name`);
      const names = [...spots.values()].map(p => p.name); assert.equal(new Set(names).size, names.length, `${m} ${s} uses a name twice`);
      for (const b of ['half', 'eco', 'pistol']) { const v = side.buys[b]; any += v.pos.length; for (const p of v.pos) { assert.ok(spots.has(p.c) && p.n >= 6 && p.pick > 0 && p.pick <= 1 && [p.win, p.kd, p.ci].every(Number.isFinite), `${m} ${s} ${b} ${p.c}`); assert.ok(p.lineups.every(l => ids.has(l.id)) && (p.either || []).every(c => v.pos.some(q => q.c === c)), `${m} ${s} ${b} ${p.c} names something that is not there`); }
        if (v.pos.length) { assert.notDeepEqual(v.pos.map(p => [p.c, p.n]), side.pos.map(p => [p.c, p.n]), `${m} ${s} ${b} is a copy of full buys`); if (v.rounds >= 40) assert.ok(v.pos.every(p => s === 'ct' ? p.held >= 0 && p.held <= 1 : 'n' in p), `${m} ${s} ${b} lacks who covers what`); if (v.rounds >= 100) assert.ok(v.pos.length >= 5, `${m} ${s} ${b} has ${v.rounds} rounds but ${v.pos.length} spots`); }
        else assert.ok(v.rounds < 60, `${m} ${s} ${b} has ${v.rounds} rounds and no spots`); } }
    if (!['vertigo', 'overpass'].includes(m)) assert.ok(any >= 15, // too few recorded games there
       `${m} has only ${any} spots on other buys`);
    for (const b of ['full', 'half', 'eco', 'pistol']) assert.ok(o.lineups.filter(l => l.buy[b]?.[0] >= 3).length >= 10, `${m} has hardly any lineups on ${b}`); }
});
test('the views from the dots can be shown', () => { // a new dot has none until it is filmed
  let all = 0;
  for (const [m, o] of Object.entries(D.maps)) for (const s of ['ct', 't']) for (const h of o.sides[s].holds) { assert.ok(h.views?.length <= 2, `${m} ${s} ${h.name}`); all += h.views.length; for (const v of h.views) assert.ok(v.share > 0 && v.share <= 1 && Number.isFinite(v.yaw) && Math.abs(v.pitch) <= 89, `${m} ${s} ${h.name}`); }
  assert.ok(all > 60, 'most pictures of the dots are gone');
});
test('no two spots show the same picture', () => { // a spot filmed under an older number names that picture
  for (const [m, M] of Object.entries(D.maps)) for (const sd of ['ct', 't']) {
    const seen = new Set();
    for (const p of [...M.sides[sd].pos, ...M.sides[sd].extra]) { const id = p.pic || `pos-${sd}-${p.c}`; if (p.pics === false) { assert.ok(!p.clip && !p.pic, `${m} ${id}`); continue; } assert.ok(!seen.has(id), `${m} ${id}`); seen.add(id); }
  }
});
test('places held most of the time have a number, not only a dot', () => { // numbers go by who stands there (wide.py); the share shown also counts who moves around inside, which is about a sixth more
  const has = (m, name) => D.maps['de_' + m].sides.ct.pos.some(p => p.name === name); for (const [m, n] of [['ancient', 'Cave'], ['anubis', 'A main corner'], ['dust2', 'A cross'], ['dust2', 'Long corner']]) assert.ok(has(m, n), `${m} lost ${n}`); assert.ok(D.maps.de_ancient.sides.ct.pos.find(p => p.name === 'Cave').hold > .4);
  for (const [m, o] of Object.entries(D.maps)) for (const s of ['ct', 't']) for (const p of o.sides[s].pos.filter(p => p.c >= 200)) assert.ok(p.n >= 12 && p.name && p.role && typeof p.pics === 'boolean' && typeof p.clip === 'boolean' && [p.x, p.y, p.z, p.yaw].every(Number.isFinite), `${m} ${s} ${p.c}`);
  for (const [m, o] of Object.entries(D.maps)) for (const [b, v] of [['full', o.sides.ct], ...Object.entries(o.sides.ct.buys)]) for (const h of v.holds) assert.ok(h.when !== 'early' || h.early < .35, `${m} ${b} ${h.name} is held in ${h.early} of rounds and is only a dot`);
});
test('no published file is too heavy', () => {
  const big = [...tracked].filter(f => !f.startsWith('pipeline/') && fs.existsSync(path.join(ROOT, f)) && fs.statSync(path.join(ROOT, f)).size > 5e6); assert.deepEqual(big, []);
});
test('the sun over every map can be read by the scripts that work out the light', () => { // pipeline/maquette/common.py takes this line as JSON
  const day = JSON.parse(fs.readFileSync(path.join(ROOT, 'looks.js'), 'utf8').match(/const DAY = (\{.*\});/)[1]); assert.deepEqual(Object.keys(day).sort(), Object.keys(D.maps).map(m => m.slice(3)).sort());
  for (const [m, d] of Object.entries(day)) assert.ok(d.time > 12 && d.time < 18 && d.noon > 20 && d.noon < 90 && Math.abs(d.turn) <= 180, m);
});
test('a saved map has everything the page asks for', () => {
  const kept = new Map(files(ROOT).map(([group, f]) => [f, group])); assert.deepEqual(missing([...kept.keys()]), []);
  const asked = [...read('index.html').matchAll(/(?:src|href)="(?!#|https?:|data:)([^"]+)"/g)].map(m => m[1]), css = [...read('style.css').matchAll(/url\(["']?(?!data:|#)([^"')]+)/g)].map(m => m[1]), icons = JSON.parse(read('manifest.webmanifest')).icons.map(i => i.src.split('?')[0]); // as sw.js looks them up
  for (const f of [...asked, ...css, ...icons]) assert.equal(kept.get(f), 'page', f + ': add it to PAGE in offline.mjs');
  for (const m of maps) for (const f of [`models/${m}.js`, `models/${m}-light.js`, `models/${m}-unfold.js`, `assets/${m}-radar.png`, ...DRAWN(m)]) assert.equal(kept.get(f), m, f);
  for (const l of listOf(ROOT).trim().split('\n')) assert.match(l, /^[0-9a-f]{64} \d+ \S+ [a-z0-9]+ \/\S*$/);
});
test('the pictures and clips have a list, with every lineup in it', async () => {
  const list = await mediaList(D.media), has = new Set(list.trim().split('\n').map(l => l.split(' ')[4])), lack = maps.flatMap(m => D.maps['de_' + m].lineups.flatMap(l => [`img/${m}/${l.id}.webp`, ...(l.clip ? [`clips/${m}/${l.id}.mp4`] : [])])).filter(f => !has.has(D.media + f));
  assert.deepEqual(lack, [], 'run python code/medialist.py for this version');
});
test('the way from the CT spawn to the T spawn is right on every map', () => { // "Turn to my side" goes by it
  const say = JSON.parse(read('app.js').match(/const T_SPAWN = (\{.*?\});/)[1].replace(/(\w+):/g, '"$1":')), window = {}; new Function('window', read('models/players.js'))(window); const at = window.MAQUETTE_PLAYERS.players.at; assert.deepEqual(Object.keys(say).sort(), [...maps].sort());
  for (const m of maps) { const [t, ct] = ['t', 'ct'].map(s => [0, 1].map(i => at[m][s].reduce((a, p) => a + p[i], 0) / at[m][s].length)), way = Math.atan2(t[0] - ct[0], ct[1] - t[1]) * 180 / Math.PI; assert.ok(Math.abs(((way - say[m] + 540) % 360) - 180) < 8, `${m}: ${Math.round(way)}, not ${say[m]}`); }
});
