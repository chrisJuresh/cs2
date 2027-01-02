// node drawings.mjs [map ...]: a line drawing of every model as it stands when it opens, from the side and from above, and turned to either side (-t, -ct), shown while the 3D loads -> assets/outlines. Run it again when the shape of a model or the opening view changes; the light does not matter.
// Each edge of the model is kept where it can be seen and the surface really turns or drops. The file holds three layers (0 cut tops, 1 walls, 2 what stands inside) in the colours of the four looks: mirage.svg#t-dark-0.
import http from 'http'; import fs from 'fs'; import path from 'path'; import { createRequire } from 'module';
const puppeteer = createRequire(process.env.PUPPETEER || import.meta.dirname + '/package.json')('puppeteer-core'), ROOT = path.resolve(import.meta.dirname, '../..'), OUT = process.env.OUT || ROOT + '/assets/outlines'; fs.mkdirSync(OUT, { recursive: true });
const ALL = ['mirage', 'dust2', 'inferno', 'nuke', 'ancient', 'anubis', 'cache', 'overpass', 'train', 'vertigo'], maps = process.argv.slice(2).length ? process.argv.slice(2) : ALL;
const LOOKS = { 't-dark': ['#dccfbc', '#a78f80', '#806a60'], 't-light': ['#6b4436', '#a07a68', '#b8957f'], 'ct-dark': ['#dfe6ea', '#8799ae', '#5f738c'], 'ct-light': ['#34506f', '#7189a6', '#8fa5bd'] }, WIDTH = [2.6, 1.8, 1.5];
const mt = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
const s = http.createServer((q, r) => { const u = decodeURIComponent(q.url.split('?')[0]), f = path.join(ROOT, u === '/' ? '/index.html' : u); if (!f.startsWith(ROOT) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': mt[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); }); await new Promise(k => s.listen(0, '127.0.0.1', k));
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, protocolTimeout: 3e5, args: process.env.SOFT ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] : ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'] }), p = await b.newPage(); p.on('pageerror', e => { console.error(e); process.exitCode = 1; });
// a free area of 900 x 660 with 12% of air on every side: PICTURED in src/index.js has to say the same
const W = 1116, H = 818, ax = 108, ay = 79.2; await p.setViewport({ width: W, height: H }); await p.emulateMediaFeatures([{ name: 'prefers-reduced-motion', value: 'reduce' }]);
await p.goto(`http://127.0.0.1:${s.address().port}/#${maps[0]}/t`); await p.addStyleTag({ content: 'body>*:not(.stage),.tools,#labels,.still{display:none!important}.stage{position:fixed!important;inset:0!important;height:auto!important}' });
await p.evaluate((ax, ay) => { window.pads = () => ({ left: ax, right: ax, top: ay, bottom: ay }); window.throws = () => []; window.markers = () => []; }, ax, ay);

function draw(W, H, fill) { // runs in the page
  const { rig, M } = scene._, K = 2, w = W * K, h = H * K; rig.jx = rig.jy = 0; rig.update(); const cam = rig.cam, e = cam.projectionMatrix.clone().multiply(cam.matrixWorldInverse).elements;
  const at = (x, y, z) => { const q = e[3] * x + e[7] * y + e[11] * z + e[15]; return [((e[0] * x + e[4] * y + e[8] * z + e[12]) / q * .5 + .5) * w, (.5 - (e[1] * x + e[5] * y + e[9] * z + e[13]) / q * .5) * h, q]; };
  let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9; for (const v of M.hull.upper) { const [a, b] = at(v.x, v.y, v.z); x0 = Math.min(x0, a); x1 = Math.max(x1, a); y0 = Math.min(y0, b); y1 = Math.max(y1, b); }
  const bw = (x1 - x0) / fill, bh = (y1 - y0) / fill, box = [(x0 + x1 - bw) / 2, (y0 + y1 - bh) / 2, bw, bh]; // what the camera fits into the free area, so this box laid over that area puts every line on its edge
  const depth = new Float32Array(w * h).fill(1e9), face = new Int32Array(w * h).fill(-1), nor = [], edges = new Map(), ids = new Map(), V = [];
  const id = (x, y, z) => { const k = Math.round(x * 150) + ',' + Math.round(y * 150) + ',' + Math.round(z * 150); let i = ids.get(k); if (i === undefined) { ids.set(k, i = V.length); V.push(at(x, y, z)); } return i; };
  for (const L of Object.values(M.levels)) {
    const of = new Map(L.meshes.filter(m => m.material.uniforms.uCapped).map(m => [m.geometry, m.material.uniforms]));
    for (const o of L.casts) {
      if (o.airy) continue; const g = o.geometry, a = g.attributes.position, ix = g.index, m = o.matrix.elements, u = of.get(g), kind = !u ? 2 : u.uCapped.value ? 0 : u.uPlaster.value ? 1 : 2;
      const to = i => { const x = a.getX(i), y = a.getY(i), z = a.getZ(i); return [m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13], m[2] * x + m[6] * y + m[10] * z + m[14]]; };
      for (let t = 0; t < ix.count; t += 3) {
        const A = to(ix.getX(t)), B = to(ix.getX(t + 1)), C = to(ix.getX(t + 2)), i = id(...A), j = id(...B), k = id(...C); if (i === j || j === k || i === k) continue;
        const a2 = V[i], b2 = V[j], c2 = V[k], ar = (b2[0] - a2[0]) * (c2[1] - a2[1]) - (b2[1] - a2[1]) * (c2[0] - a2[0]); if (ar >= 0) continue; // turned away
        const n = [(B[1] - A[1]) * (C[2] - A[2]) - (B[2] - A[2]) * (C[1] - A[1]), (B[2] - A[2]) * (C[0] - A[0]) - (B[0] - A[0]) * (C[2] - A[2]), (B[0] - A[0]) * (C[1] - A[1]) - (B[1] - A[1]) * (C[0] - A[0])], l = Math.hypot(...n) || 1, f = nor.length / 3; nor.push(n[0] / l, n[1] / l, n[2] / l);
        for (const [p, q] of [[i, j], [j, k], [k, i]]) { const key = p < q ? p * 4e6 + q : q * 4e6 + p, was = edges.get(key); if (was === undefined || kind < was) edges.set(key, kind); }
        const X0 = Math.max(0, Math.ceil(Math.min(a2[0], b2[0], c2[0]) - .5)), X1 = Math.min(w - 1, Math.floor(Math.max(a2[0], b2[0], c2[0]) - .5)), Y0 = Math.max(0, Math.ceil(Math.min(a2[1], b2[1], c2[1]) - .5)), Y1 = Math.min(h - 1, Math.floor(Math.max(a2[1], b2[1], c2[1]) - .5));
        for (let y = Y0; y <= Y1; y++) for (let x = X0; x <= X1; x++) { const px = x + .5, py = y + .5, wa = ((b2[0] - px) * (c2[1] - py) - (b2[1] - py) * (c2[0] - px)) / ar, wb = ((c2[0] - px) * (a2[1] - py) - (c2[1] - py) * (a2[0] - px)) / ar, wc = 1 - wa - wb; if (wa < -1e-4 || wb < -1e-4 || wc < -1e-4) continue; const z = 1 / (wa / a2[2] + wb / b2[2] + wc / c2[2]), s = y * w + x; if (z < depth[s]) { depth[s] = z; face[s] = f; } }
      }
    }
  }
  const runs = [[], [], []], LONG = [6, 9, 18], SHOWN = [5, 8, 15], GAP = [7, 4, 3];
  for (const [key, kind] of edges) {
    const p = Math.floor(key / 4e6), A = V[p], B = V[key - p * 4e6], dx = B[0] - A[0], dy = B[1] - A[1], len = Math.hypot(dx, dy); if (len < LONG[kind]) continue;
    const nx = -dy / len * 1.8, ny = dx / len * 1.8, n = Math.max(2, Math.round(len / 2.5)); let from = -1, miss = 0; const end = (a, b) => { if ((b - a) / n * len >= SHOWN[kind]) runs[kind].push([A[0] + dx * a / n, A[1] + dy * a / n, A[0] + dx * b / n, A[1] + dy * b / n]); };
    for (let i = 0; i <= n; i++) {
      const t = Math.min(.98, Math.max(.02, i / n)), x = A[0] + dx * t, y = A[1] + dy * t, z = 1 / ((1 - t) / A[2] + t / B[2]), s1 = Math.floor(y + ny) * w + Math.floor(x + nx), s2 = Math.floor(y - ny) * w + Math.floor(x - nx); let ok = false;
      if (x > 3 && y > 3 && x < w - 3 && y < h - 3) { const z1 = depth[s1], z2 = depth[s2], near = Math.min(z1, z2); if (Math.abs(near - z) < .12) { const a = face[s1] * 3, b = face[s2] * 3; ok = Math.abs(z1 - z2) > .35 || a < 0 || b < 0 || nor[a] * nor[b] + nor[a + 1] * nor[b + 1] + nor[a + 2] * nor[b + 2] < .8; } }
      if (ok) { if (from < 0) from = i; miss = 0; } else if (from >= 0 && ++miss > GAP[kind]) { end(from, i - miss); from = -1; miss = 0; }
    }
    if (from >= 0) end(from, n - miss);
  }
  const join = rs => { // ends that meet become one line, and doubles go
    const k = (x, y) => Math.round(x) * 8192 + Math.round(y), seen = new Set(), meet = new Map(), all = []; let out = '';
    for (const r of rs) { const a = k(r[0], r[1]), b = k(r[2], r[3]), d = a < b ? a + '_' + b : b + '_' + a; if (a === b || seen.has(d)) continue; seen.add(d); const s = { a, b }; all.push(s); for (const e of [a, b]) (meet.get(e) || meet.set(e, []).get(e)).push(s); }
    for (const s of all) {
      if (s.used) continue; s.used = true; const c = [s.a, s.b];
      for (const head of [true, false]) for (;;) { const e = head ? c[c.length - 1] : c[0], t = meet.get(e).find(x => !x.used); if (!t) break; t.used = true; const o = t.a === e ? t.b : t.a; head ? c.push(o) : c.unshift(o); }
      const pt = c.map(v => [Math.floor(v / 8192), v % 8192]); for (let i = 1; i < pt.length - 1;) { const [a, b, d] = [pt[i - 1], pt[i], pt[i + 1]]; if (Math.abs((b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])) / (Math.hypot(d[0] - a[0], d[1] - a[1]) || 1) < .8) pt.splice(i, 1); else i++; }
      out += `M${pt[0][0]} ${pt[0][1]}l` + pt.slice(1).map((v, i) => `${v[0] - pt[i][0]} ${v[1] - pt[i][1]}`).join(' ').replace(/ -/g, '-');
    }
    return out; };
  return { box, paths: runs.map(join) };
}
for (const m of maps) for (const turn of ['', '-t', '-ct']) for (const view of ['', '-top']) {
  await p.evaluate((m, top, side) => { turning = !!side; st.cam = top ? 'top' : '3d'; go({ ...FRESH, cam: st.cam, map: m, side: side || 't', view: 'lineups' }); }, m, !!view, turn.slice(1));
  await p.waitForFunction(m => scene._.M?.id === m && !document.querySelector('#wait').textContent, { timeout: 120000, polling: 50 }, m);
  await p.evaluate(top => { scene.resize(); scene.setPads(pads()); scene.setView(top ? 'top' : '3d'); scene.setFacing(facing(), 0); scene.setLevel('upper'); scene.reset(); }, !!view); await new Promise(k => setTimeout(k, 300));
  const r = await p.evaluate(`(${draw})(${W}, ${H}, ${view ? .97 : .985})`), box = r.box.map(v => +v.toFixed(2));
  fs.writeFileSync(`${OUT}/${m}${view}${turn}.svg`, `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${box.join(' ')}" fill="none" stroke-linejoin="round" stroke-linecap="round"><style>use{display:none}use:target{display:inline}</style><defs>${r.paths.map((d, i) => `<path id="p${i}" stroke-width="${WIDTH[i]}" d="${d}"/>`).join('')}</defs>${Object.entries(LOOKS).flatMap(([k, c]) => c.map((x, i) => `<use id="${k}-${i}" href="#p${i}" stroke="${x}"/>`)).join('')}</svg>\n`);
  console.log(m + view + turn, Math.round(fs.statSync(`${OUT}/${m}${view}${turn}.svg`).size / 1024) + ' KB');
}
await b.close(); process.exit();
