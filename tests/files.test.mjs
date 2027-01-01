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
test('no published file is too heavy', () => {
  const big = [...tracked].filter(f => !f.startsWith('pipeline/') && fs.existsSync(path.join(ROOT, f)) && fs.statSync(path.join(ROOT, f)).size > 5e6); assert.deepEqual(big, []);
});
