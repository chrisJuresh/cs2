// Serves the site exactly as it is in the repository: node serve.mjs [port]
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import { listOf, buildOf } from '../offline.mjs';
export const ROOT = path.resolve(import.meta.dirname, '..');
const TYPES = {'.html':'text/html; charset=utf-8', '.js':'text/javascript', '.css':'text/css', '.svg':'image/svg+xml', '.webp':'image/webp', '.png':'image/png', '.woff2':'font/woff2', '.mp4':'video/mp4', '.webmanifest':'application/manifest+json', '.cfg':'text/plain'};
// what offline.mjs makes on a release, with three small made-up files in place of the gigabyte of pictures and clips. Like those they are on another host: localhost, where the page is on 127.0.0.1
const MEDIA = [[1, 'image/webp', 'mirage', 'img/mirage'], [2, 'video/mp4', 'mirage', 'clips/mirage'], [3, 'image/webp', 'nuke', 'img/nuke']], media = port => MEDIA.map(([n, type, map, d]) => `${String(n).repeat(32)} 6 ${type} ${map} http://localhost:${port}/media/${d}/made-up.${type === 'video/mp4' ? 'mp4' : 'webp'}\n`).join('');
/** `later` is what another release would have: {'/style.css':'...'} */
export function site(later = {}) {
  let list; const made = {'/offline.txt':port => list ||= listOf(ROOT, media(port), later), '/build.txt':port => buildOf(ROOT, made['/offline.txt'](port))};
  return http.createServer((q, r) => {
    let p, f; try { p = decodeURIComponent(new URL(q.url, 'http://x').pathname); f = path.join(ROOT, p); } catch { r.writeHead(400); return r.end(); }
    if (made[p]) { r.writeHead(200, {'content-type':'text/plain'}); return r.end(made[p](q.socket.localPort)); }
    if (p.startsWith('/media/')) { r.writeHead(200, {'access-control-allow-origin':'*'}); return r.end('123456'); }
    if (later[p] != null) { r.writeHead(200, {'content-type':TYPES[path.extname(p)]}); return r.end(later[p]); }
    if (f !== ROOT && !f.startsWith(ROOT + path.sep)) { r.writeHead(403); return r.end(); }
    if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
    if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); }
    r.writeHead(200, {'content-type':TYPES[path.extname(f)] || 'application/octet-stream'}); fs.createReadStream(f).pipe(r);
  });
}
if (import.meta.filename === process.argv[1]) site().listen(+(process.argv[2] || 4173), '127.0.0.1');
