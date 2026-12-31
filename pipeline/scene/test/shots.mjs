// node test/shots.mjs out-prefix '<query>' WxH[@dpr] 'js;;name' 'js;;name' ...   each step runs js, waits for rest, saves name.png
import http from 'http'; import fs from 'fs'; import path from 'path'; import puppeteer from 'puppeteer-core';
const WT = path.resolve(import.meta.dirname, '../../..'), DATA = 'F:/cs2-data/maquette', OUT = DATA + '/scene-review'; fs.mkdirSync(OUT, { recursive: true });
const mt = { '.html': 'text/html', '.js': 'text/javascript', '.png': 'image/png', '.css': 'text/css', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]), f = u.startsWith('/standin/') ? path.join(DATA, u) : path.join(WT, u); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': mt[path.extname(f)] || 'application/octet-stream', 'cache-control': 'no-store' }); fs.createReadStream(f).pipe(r); });
await new Promise(k => srv.listen(0, '127.0.0.1', k));
const [prefix, ...jobs] = process.argv.slice(2);
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'], protocolTimeout: 60000 });
try {
  let p; for (const j of jobs) {
    if (j.startsWith('open ')) { const [, q, size, url] = j.split(' '), [, w, h, d] = size.match(/(\d+)x(\d+)(?:@([\d.]+))?/); p && await p.close(); p = await b.newPage(); p.on('pageerror', e => console.log('PAGEERR', e.message)); p.on('console', m => ['error', 'warn'].includes(m.type()) && console.log(m.type(), m.text().slice(0, 1500)));
      await p.setViewport({ width: +w, height: +h, deviceScaleFactor: +(d || 1), hasTouch: +w < 500 }); await p.goto(url ? url.startsWith('file:') ? url : `http://127.0.0.1:${srv.address().port}${url}` : `http://127.0.0.1:${srv.address().port}/pipeline/scene/test/test.html?${q}`); if (url) { await p.evaluate('window.rest=()=>new Promise(r=>setTimeout(r,500))'); await new Promise(r => setTimeout(r, 4000)); continue; } await p.waitForFunction('window.ready', { timeout: 15000 }); continue; }
    const [js, name, how] = j.split(';;'), t = Date.now(), v = await p.evaluate(`(async()=>{${js}})()`); if (how !== 'now') await p.evaluate('rest()'); if (v !== undefined) console.log(name || '', JSON.stringify(v));
    if (name) { await p.screenshot({ path: `${OUT}/${prefix}-${name}.png` }); } console.log((name || '-'), Date.now() - t, 'ms');
  }
} catch (e) { console.log('FAILED', e.message); } finally { await b.close(); srv.close(); }
