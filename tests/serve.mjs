// Serves the site exactly as it is in the repository: node serve.mjs [port]
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
export const ROOT = path.resolve(import.meta.dirname, '..');
const TYPES = {'.html':'text/html; charset=utf-8', '.js':'text/javascript', '.css':'text/css', '.svg':'image/svg+xml', '.webp':'image/webp', '.png':'image/png', '.woff2':'font/woff2', '.mp4':'video/mp4', '.webmanifest':'application/manifest+json'};
http.createServer((q, r) => {
  let f; try { f = path.join(ROOT, decodeURIComponent(new URL(q.url, 'http://x').pathname)); } catch { r.writeHead(400); return r.end(); }
  if (f !== ROOT && !f.startsWith(ROOT + path.sep)) { r.writeHead(403); return r.end(); }
  if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, 'index.html');
  if (!fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, {'content-type':TYPES[path.extname(f)] || 'application/octet-stream'}); fs.createReadStream(f).pipe(r);
}).listen(+(process.argv[2] || 4173), '127.0.0.1');
