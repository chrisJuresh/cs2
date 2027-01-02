// Opens every place, position and lineup on every map, wide and narrow, without the 3D
import fs from 'node:fs'; import path from 'node:path'; import { test, expect, MAPS, flatOnly } from './page.js';
const ROOT = path.resolve(import.meta.dirname, '..');
// data.js can name a media host: ask it for every file, 20 at a time, trying twice more before calling one missing
async function notHosted(urls) {
  const bad = [], left = [...urls], ok = async u => { for (let i = 0; i < 3; i++) { try { const r = await fetch(u, {method:'HEAD', signal:AbortSignal.timeout(15_000)}); if (r.ok) return true; if (r.status === 404) return false; } catch {} await new Promise(k => setTimeout(k, 1000 * (i + 1))); } return false; };
  await Promise.all(Array.from({length:20}, async () => { for (let u; (u = left.pop());) if (!await ok(u)) bad.push(u); })); return bad;
}
for (const map of MAPS) for (const width of [1440, 360]) test(`${map} at ${width}`, async ({ page }) => {
  await flatOnly(page);
  await page.route(/\.(webp|mp4)$/, r => r.abort()); // looked up on disk below, which is quicker
  await page.emulateMedia({reducedMotion:'reduce'}); await page.setViewportSize({width, height:900}); await page.goto(`/#${map}/t`);
  const r = await page.evaluate(() => {
    const bad = new Set(), files = new Set(), o = {push:false, focus:false}; let n = 0;
    const look = t => { n++; const s = document.querySelector('#slab'), y = document.querySelector('.types');
      if (y && y.lastElementChild.getBoundingClientRect().right > y.getBoundingClientRect().right + 1) bad.add('filters run over: ' + t);
      if (s.scrollWidth > s.clientWidth + 1 || document.documentElement.scrollWidth > innerWidth) bad.add('too wide: ' + t);
      const w = /undefined|NaN|\bnull\b/.exec(s.innerText); if (w) bad.add(`"${w[0]}" shown: ${t}`);
      for (const e of s.querySelectorAll('img[src],video[src],video[poster],source[src]')) for (const a of ['src', 'poster']) if (e.getAttribute(a)) files.add(e.getAttribute(a)); };
    for (const side of ['t', 'ct']) for (const buy of Object.keys(BUYS)) {
      go({...FRESH, view:'lineups', side, buy}, o); look(side); const ls = lineups().filter(l => l.side === side);
      for (const g of places()) { go({...FRESH, view:'lineups', place:g.key}, o); look('place ' + g.key); }
      for (const l of ls) { go({...FRESH, view:'lineups', id:l.id}, o); look(l.id); }
      go({...FRESH, view:'positions'}, o); look('positions');
      S().pos.forEach((x, i) => { go({...FRESH, view:'positions', pos:i}, o); look('position ' + i); });
      (S().holds || []).forEach((x, i) => { go({...FRESH, view:'positions', hold:i}, o); look('held spot ' + i); });
    }
    return {n, bad:[...bad], files:[...files]};
  });
  expect(r.n).toBeGreaterThan(20); expect(r.bad.slice(0, 10)).toEqual([]);
  expect(r.files.length).toBeGreaterThan(20); const hosted = r.files.filter(f => /^https:/.test(f)), local = r.files.filter(f => !/^https:/.test(f));
  expect(local.filter(f => !fs.existsSync(path.join(ROOT, f))).slice(0, 10), 'missing pictures').toEqual([]);
  if (width === 1440) expect((await notHosted(hosted)).slice(0, 10), 'pictures and clips missing from the media host').toEqual([]); // the narrow page names the same files
});
