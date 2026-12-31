// Render review pictures on the CPU (software GL). node view.mjs <map> <out prefix> [shots json]
import http from 'http'; import fs from 'fs'; import path from 'path'; import {fileURLToPath} from 'url'; import puppeteer from 'puppeteer-core';
const HERE = path.dirname(fileURLToPath(import.meta.url)), SITE = path.resolve(HERE, '../..'), mt = {'.html': 'text/html', '.js': 'text/javascript'};
export async function boot() {
  const s = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]), f = u.startsWith('/models/') ? path.join(SITE, u) : path.join(HERE, u); if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, {'content-type': mt[path.extname(f)] || 'application/octet-stream'}); fs.createReadStream(f).pipe(r); });
  await new Promise(k => s.listen(0, '127.0.0.1', k));
  const b = await puppeteer.launch({executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--disable-gpu-compositing'], protocolTimeout: 600000});
  const p = await b.newPage(); p.on('pageerror', e => console.log('PAGEERR', e.message)); p.on('console', m => m.type() === 'error' && console.log(m.text().slice(0, 300))); await p.goto(`http://127.0.0.1:${s.address().port}/view.html`); await p.waitForFunction('window.ready');
  return {p, close: async () => { await b.close(); s.close(); }};
}
const save = (u, f) => fs.writeFileSync(f, Buffer.from(u.split(',')[1], 'base64'));
if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [,, m, out, js] = process.argv, t = Date.now(), {p, close} = await boot(); const x = await p.evaluate(m => load(m), m);
  const b = x.bounds, w = b.max[0] - b.min[0], h = b.max[1] - b.min[1], shots = js ? JSON.parse(js) : [{n: 'sw', az: 235}, {n: 'se', az: 305}, {n: 'top', box: [b.min[0] - 60, b.min[1] - 60, b.max[0] + 60, b.max[1] + 60], w: Math.round(1400 * w / Math.max(w, h)), h: Math.round(1400 * h / Math.max(w, h))}];
  for (const o of shots) { await p.evaluate(l => level(l), o.lv || 'all'); save(await p.evaluate((o, w, h) => shot(o, w, h), o, o.w || 1600, o.h || 1100), `${out}_${o.n}.png`); }
  await close(); console.log('shots', shots.length, ((Date.now() - t) / 1000).toFixed(1) + 's');
}
