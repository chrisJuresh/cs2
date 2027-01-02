// How heavy the page is on a tablet: node test/bench.mjs [hash] [--gpu] [--cpu=6] [--root=folder] [--trace=file]
// Draws without the graphics card (SwiftShader), which is about as fast as a cheap tablet's own, and slows the processor down. --gpu uses the real one, to look at the page's own work alone.
import http from 'http'; import fs from 'fs'; import path from 'path'; import { createRequire } from 'module';
const HERE = import.meta.dirname, arg = (k, d) => { const a = process.argv.find(x => x.startsWith(`--${k}`)); return a ? a.split('=')[1] ?? true : d; };
const ROOT = path.resolve(arg('root', path.join(HERE, '../../..'))), { chromium } = createRequire(path.join(HERE, '../../../tests/x.js'))('@playwright/test');
const mt = { '.html': 'text/html', '.js': 'text/javascript', '.png': 'image/png', '.css': 'text/css', '.woff2': 'font/woff2', '.svg': 'image/svg+xml', '.webp': 'image/webp' };
const srv = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]), f = u === '/scene.js' && arg('scene') ? path.resolve(arg('scene')) : path.join(ROOT, u === '/' ? 'index.html' : u); if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': mt[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
await new Promise(k => srv.listen(0, '127.0.0.1', k));
const hash = process.argv.slice(2).find(a => !a.startsWith('--')) || 'mirage/t', gpu = arg('gpu', false), cpu = +arg('cpu', gpu ? 6 : 1);
const b = await chromium.launch({ channel: 'chromium', args: gpu ? ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=d3d11'] : ['--enable-unsafe-swiftshader', '--use-angle=swiftshader', '--ignore-gpu-blocklist'] });
const ctx = await b.newContext({ viewport: { width: 1333, height: 752 }, deviceScaleFactor: 1.5, hasTouch: true, isMobile: true, userAgent: 'Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0.0.0 Safari/537.36' });
const p = await ctx.newPage(), cdp = await ctx.newCDPSession(p); p.on('pageerror', e => console.log('PAGE ERROR', e.message)); if (cpu > 1) await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu });
await p.addInitScript(() => { window.__long = []; new PerformanceObserver(l => { for (const e of l.getEntries()) window.__long.push([Math.round(e.startTime), Math.round(e.duration)]); }).observe({ type: 'longtask', buffered: true }); });
const t0 = Date.now(); await p.goto(`http://127.0.0.1:${srv.address().port}/#${hash}`); await p.waitForFunction("document.documentElement.classList.contains('ready') && !document.querySelector('#wait').textContent", null, { timeout: 120000 }); console.log('map shown after', Date.now() - t0, 'ms');
console.log('long tasks while loading', JSON.stringify(await p.evaluate('window.__long.splice(0)')));
const idle = async () => { const t = Date.now(); await p.waitForFunction('scene.info.idle', null, { timeout: 300000, polling: 50 }); return Date.now() - t; }; console.log('at rest after', await idle(), 'ms');
const trace = arg('trace', false); if (trace) await cdp.send('Tracing.start', { transferMode: 'ReturnAsStream', traceConfig: { includedCategories: ['devtools.timeline', 'toplevel', 'cc', 'viz', 'gpu'] } });
// the map turns and moves for a few seconds; a readback at the end of each frame makes the drawing itself count
const move = (name, secs, step) => p.evaluate(async ([secs, step, name]) => {
  const { rig, st } = scene._, gl = st.R.getContext(), px = new Uint8Array(4), f = new Function('rig', 'i', step), d = [], draw = []; const frame = st.frame.bind(st);
  st.frame = (...a) => { const t = performance.now(); frame(...a); gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); draw.push(performance.now() - t); };
  let last = performance.now(), end = last + secs * 1000, i = 0; while (last < end) { f(rig, i++); scene.zoom(1); const now = await new Promise(requestAnimationFrame); d.push(now - last); last = now; }
  st.frame = frame; const s = a => { a = a.slice(a.length > 8 ? 3 : 0).sort((x, y) => x - y); if (!a.length) return 'none'; return `${(a.reduce((x, y) => x + y, 0) / a.length).toFixed(1)} avg, ${a[a.length * .95 | 0].toFixed(1)} p95`; }; return `${name}: frame ${s(d)} ms | drawing ${s(draw)} ms | ${d.length} frames, scale ${st.scale.toFixed(2)}`;
}, [secs, step, name]);
console.log(await move('turn', 3, 'rig.goal.az += .012')); console.log('   rest after', await idle(), 'ms');
console.log(await move('close up', 3, 'rig.goal.h = 14; rig.goal.az += .008')); console.log('   rest after', await idle(), 'ms');
console.log('long tasks', JSON.stringify(await p.evaluate('window.__long.splice(0)')));
if (trace) { const done = new Promise(r => cdp.once('Tracing.tracingComplete', r)); await cdp.send('Tracing.end'); const { stream } = await done; let s = ''; for (;;) { const c = await cdp.send('IO.read', { handle: stream }); s += c.data; if (c.eof) break; } fs.writeFileSync(trace, s); }
await b.close(); srv.close();
