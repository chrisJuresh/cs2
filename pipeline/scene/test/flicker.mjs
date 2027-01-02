// node test/flicker.mjs [--out folder] [--tag name] [--at earlier.json] [--models /folder/] [map ...]   Finds surfaces that flicker while a map moves: two faces in the same place, taking turns to be in front.
// --at also takes pictures of the worst views of an earlier run, to compare.
// Each view is drawn a few times with the camera moved by far less than a pixel. A sound model gives the same picture every time.
import http from 'http'; import fs from 'fs'; import path from 'path'; import puppeteer from 'puppeteer-core';
const WT = path.resolve(import.meta.dirname, '../../..'), arg = process.argv.slice(2), opt = (k, d) => { const i = arg.indexOf('--' + k); return i < 0 ? d : arg.splice(i, 2)[1]; };
const OUT = opt('out', 'F:/cs2-data/maquette/scene-review'), TAG = opt('tag', 'flicker'), AT = opt('at', ''), MODELS = opt('models', '/models/'), JOBS = +opt('jobs', 3), PICS = +opt('pics', 1), MAPS = arg.length ? arg : ['ancient', 'anubis', 'cache', 'dust2', 'inferno', 'mirage', 'nuke', 'overpass', 'train', 'vertigo']; fs.mkdirSync(OUT, { recursive: true }); const old = AT ? JSON.parse(fs.readFileSync(AT, 'utf8')) : {};
const mt = { '.html': 'text/html', '.js': 'text/javascript', '.woff2': 'font/woff2' };
const srv = http.createServer((q, r) => { const f = path.join(WT, decodeURIComponent(q.url.split('?')[0])); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { r.writeHead(404); return r.end(); } r.writeHead(200, { 'content-type': mt[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r); });
await new Promise(k => srv.listen(0, '127.0.0.1', k));
const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true, args: process.env.SOFT ? ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] : ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'], protocolTimeout: 6e5 });
const measure = async (map, pics, again) => { // runs in the page
  await s.loadMap(map, { ov: D.maps['de_' + map].ov, name: map }); await wait(2600); const { st, rig, M } = s._, R = st.R, W = st.w, H = st.h, V = rig.cur.t.constructor, RAD = Math.PI / 180, res = [];
  s._.tw.m.clear?.(); st.frame = () => {}; st.pace = () => {}; // the page's own frames stop here
  const draw = Object.getPrototypeOf(st).frame.bind(st); let fxg = st.scene.children.filter(o => o.isGroup)[1]; if (fxg) fxg.visible = false; st.light.uTime.value = 0;
  const rt = st.acc.clone(); rt.texture.type = 1009; const px = () => { const a = new Uint8Array(W * H * 4); R.readRenderTargetPixels(rt, 0, 0, W, H, a); return a; };
  const shot = (p, e) => { rig.cur = { ...p, t: p.t.clone(), h: p.h * (1 + e) }; rig.fp = 0; draw(rig, false); st.out(st.rt.texture, rt); return px(); };
  for (const level of M.hasLower ? ['upper', 'lower'] : ['upper']) {
    for (const l of Object.values(M.levels)) { const on = level === 'upper' || l.name === 'lower'; for (const o of l.meshes) o.visible = on && o.renderOrder !== 16; } // rain, steam and dust move by themselves
    const step = 9, at = []; for (let x = -M.half.x + step / 2; x < M.half.x; x += step) for (let z = -M.half.z + step / 2; z < M.half.z; z += step) { const y = M.topAt(x, z, level === 'lower'); if (y >= 0) at.push(new V(x, 1, z)); }
    const views = []; for (const [i, t] of at.entries()) for (let a = 0; a < 6; a++) views.push({ t, az: (a * 60 + i * 17) * RAD, el: [28, 47, 65][(a + i) % 3] * RAD, h: [11, 16][i % 2], fov: 23 });
    for (let a = 0; a < 8; a++) views.push({ t: new V(0, 0, 0), az: a * 45 * RAD, el: 47 * RAD, h: M.rad * 1.9, fov: 23 });
    for (const v of again.filter(v => v.level === level)) views.push({ t: new V(...v.t), az: v.az, el: v.el, h: v.h, fov: 23, keep: 1 });
    for (const v of views) {
      const f = [0, 2e-6, -3e-6, 5e-6, -7e-6].map(e => shot(v, e)); let n = 0; const hit = [], on = new Uint8Array(W * H), raw = new Uint8Array(W * H); let patch = 0, where = null;
      for (let i = 0; i < W * H; i++) { let d = 0; for (let c = 0; c < 3; c++) { let lo = 255, hi = 0; for (const a of f) { const q = a[i * 4 + c]; if (q < lo) lo = q; if (q > hi) hi = q; } d = Math.max(d, hi - lo); } if (d > 14) { n++; hit.push(i); raw[i] = 1; } }
      // the largest solid patch tells a flickering face from the lone pixels and thin lines along edges
      for (const i of hit) if (raw[i + 1] && raw[i + W] && raw[i + W + 1]) on[i] = on[i + 1] = on[i + W] = on[i + W + 1] = 1;
      for (const i of hit) if (on[i]) { const todo = [i]; on[i] = 0; let k = 0; while (todo.length) { const j = todo.pop(); k++; for (const q of [j - 1, j + 1, j - W, j + W]) if (on[q]) { on[q] = 0; todo.push(q); } } if (k > patch) { patch = k; where = [i % W + 1, (i / W | 0) + 1]; } }
      // the line of sight through it, in the game's units
      if (where) { shot(v, 0); const [e, q] = [-1, 1].map(z => new V(where[0] / W * 2 - 1, where[1] / H * 2 - 1, z).unproject(rig.cam)).map(o => [(o.x - M.off.x) * 100, -(o.z - M.off.z) * 100, (o.y - M.off.y) * 100].map(Math.round)); where = [e, q]; }
      res.push({ level, n, patch, where, v: { t: [v.t.x, v.t.y, v.t.z], az: v.az, el: v.el, h: v.h }, hit: n > 60 || v.keep ? hit : null, a: n > 60 || v.keep ? f[0] : null, keep: v.keep }); const k = res.filter(r => r.hit && !r.keep).sort((p, q) => q.patch - p.patch); for (const r of k.slice(pics)) r.hit = r.a = null;
    }
  }
  const pictures = res.filter(r => r.hit).sort((p, q) => (q.keep || 0) - (p.keep || 0) || (q.keep ? 0 : q.patch - p.patch)).map(r => [0, 1].map(mark => { const c = document.createElement('canvas'); c.width = W; c.height = H; const g = c.getContext('2d'), d = g.createImageData(W, H); for (let y = 0; y < H; y++) d.data.set(r.a.subarray((H - 1 - y) * W * 4, (H - y) * W * 4), y * W * 4); if (mark) for (const i of r.hit) { const o = ((H - 1 - (i / W | 0)) * W + i % W) * 4; d.data[o] = 255; d.data[o + 1] = 0; d.data[o + 2] = 255; } for (let i = 3; i < d.data.length; i += 4) d.data[i] = 255; g.putImageData(d, 0, 0); return c.toDataURL('image/png').split(',')[1]; }));
  const own = res.filter(r => !r.keep), tot = own.reduce((q, r) => q + r.n, 0); return { map, views: own.length, perMillion: +(tot / (own.length * W * H) * 1e6).toFixed(1), worst: own.sort((p, q) => q.n - p.n).slice(0, 3).map(r => ({ n: r.n, patch: r.patch, level: r.level, ...r.v })), ...own.reduce((a, r) => r.patch > a.patch ? { patch: r.patch, where: r.where } : a, { patch: 0 }), pictures };
};
let fail = 0; const queue = [...MAPS], all = {}, t0 = Date.now();
await Promise.all(Array.from({ length: Math.min(JOBS, MAPS.length) }, async () => {
  for (let map; (map = queue.shift());) {
    const p = await b.newPage(); p.on('pageerror', e => console.log(map, 'PAGEERR', e.message)); await p.setViewport({ width: 1100, height: 760 });
    try {
      await p.goto(`http://127.0.0.1:${srv.address().port}/pipeline/scene/test/test.html?models=${MODELS}&still&pads={"right":0}`); await p.waitForFunction('window.ready'); const r = await p.evaluate(measure, map, PICS, old[map]?.worst || []);
      r.pictures.forEach((x, i) => x.forEach((d, k) => fs.writeFileSync(`${OUT}/${TAG}-${map}-${i}${k ? '-marked' : ''}.png`, Buffer.from(d, 'base64')))); delete r.pictures; all[map] = r; console.log(map, r.views, 'views', r.perMillion, 'flickering pixels per million, worst', r.worst.map(w => w.n).join(' '), '| largest solid patch', r.patch, ((Date.now() - t0) / 1000).toFixed(0) + 's');
    } catch (e) { fail = 1; console.log(map, 'FAILED', e.message.slice(0, 300)); } await p.close();
  }
}));
fs.writeFileSync(`${OUT}/${TAG}.json`, JSON.stringify(all, null, 1)); await b.close(); srv.close(); process.exitCode = fail;
