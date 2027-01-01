// What can be checked without a browser: node --test files.test.mjs
import test from 'node:test'; import assert from 'node:assert/strict'; import fs from 'node:fs'; import path from 'node:path'; import vm from 'node:vm'; import { execFileSync } from 'node:child_process';
const ROOT = path.resolve(import.meta.dirname, '..'), read = f => fs.readFileSync(path.join(ROOT, f), 'utf8');
const tracked = new Set(execFileSync('git', ['ls-files', '-z', '-c', '-o', '--exclude-standard'], {cwd:ROOT, encoding:'utf8', maxBuffer:1 << 26}).split('\0').filter(Boolean)); // exact capitals, as on the server
const box = {window:{}}; vm.runInNewContext(read('data.js'), box); const D = box.window.OPENING_BOOK, maps = Object.keys(D.maps).map(k => k.replace('de_', ''));
const missing = list => list.filter(f => !tracked.has(f));

test('every file index.html and style.css name is there', () => {
  const html = [...read('index.html').matchAll(/(?:src|href)="(?!#|https?:|data:|\.\/")([^"]+)"/g)].map(m => m[1]), css = [...read('style.css').matchAll(/url\(["']?(?!data:|#)([^"')]+)/g)].map(m => m[1]);
  assert.ok(html.length > 3); assert.deepEqual(missing([...html, ...css]), []);
});
test('every map has its model, real light, loading pictures and radar', () => {
  assert.equal(maps.length, 10);
  assert.deepEqual(missing(maps.flatMap(m => [`models/${m}.js`, `models/${m}-light.js`, ...['ct-dark', 'ct-light', 't-dark', 't-light'].map(k => `assets/still/${m}-${k}.webp`), `assets/${m}-radar.png`, ...(D.maps['de_' + m].ov.low != null ? [`assets/${m}-lower.png`] : [])])), []);
});
test('every map has its light worked out: sky, bounced light on each level, lamps', () => {
  for (const m of maps) { const b = {window:{}}; vm.runInNewContext(read(`models/${m}-light.js`), b); const l = b.window.MAQUETTE_LIGHT[m], levels = Object.keys(l.sky);
    assert.ok(l.parts.length && l.frame.every(Number.isFinite) && levels.length === (D.maps['de_' + m].ov.low != null ? 2 : 1), m);
    assert.ok(l.bounce && l.bounce.range.length === 4 && l.bounce.range.every(v => Number.isFinite(v) && v >= 0), m + ' has no bounced light: run bounce.py after light.py');
    for (const k of levels) { const v = l.bounce.levels[k]; assert.ok(v && v.up.startsWith('data:image/webp') && v.side.startsWith('data:image/webp') && v.floor[1] >= v.floor[0], `${m} ${k}`); }
    assert.ok(l.glow && (m === 'dust2' || levels.some(k => l.glow[k]?.halo?.length)), m + ' has no shining lamps: run glow.py after light.py'); }        // Dust2's few lamps all hang above the cut or under the floor
});
test('lineups have what the page needs', () => {
  for (const m of maps) { const o = D.maps['de_' + m], ids = new Set(o.lineups.map(l => l.id)); assert.equal(ids.size, o.lineups.length, m + ' has a repeated id');
    for (const l of o.lineups) { assert.ok(['smoke', 'molotov', 'flash', 'he'].includes(l.type) && ['t', 'ct'].includes(l.side), l.id); for (const p of [l.stand, l.land]) assert.ok(p.length === 3 && p.every(Number.isFinite), l.id); assert.ok(l.path.length >= 6 && l.path.length % 3 === 0 && l.path.every(Number.isFinite), l.id + ' path'); }
    for (const s of ['t', 'ct']) for (const p of o.sides[s].pos) for (const l of p.lineups || []) assert.ok(ids.has(typeof l === 'string' ? l : l.id), `${m} ${s} position names a lineup that is not there`); }
});
test('positions have the numbers their order is made from', () => {
  for (const m of maps) for (const s of ['t', 'ct']) { const o = D.maps['de_' + m].sides[s]; assert.ok(o.base > 0 && o.pos.length, m + ' ' + s); for (const p of o.pos) assert.ok([p.win, p.kd].every(Number.isFinite) && [p.ci, p.pick, p.n].every(v => v > 0) && Number.isInteger(p.kills) && p.kills >= p.fk, `${m} ${s} ${p.name}`); }
});
test('who plays together is there and agrees both ways', () => {
  for (const m of maps) { const { t, ct } = D.maps['de_' + m].sides, by = new Map(ct.pos.map(p => [p.c, p]));
    for (const p of ct.pos) { assert.ok(p.held > 0 && p.held <= 1 && p.two >= 0 && Array.isArray(p.either), `${m} ct ${p.name}`); for (const c of p.either) assert.ok(by.get(c)?.either.includes(p.c) && by.get(c).held === p.held, `${m} ct ${p.name} with ${c}`); }
    for (const p of t.pos) if (p.n_player >= 15) assert.ok(p.group >= 1 && p.group <= 5 && p.alone >= 0 && typeof p.solo === 'boolean', `${m} t ${p.name}`); }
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
test('no published file is too heavy', () => {
  const big = [...tracked].filter(f => !f.startsWith('pipeline/') && fs.existsSync(path.join(ROOT, f)) && fs.statSync(path.join(ROOT, f)).size > 5e6); assert.deepEqual(big, []);
});
