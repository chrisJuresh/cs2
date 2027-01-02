// What can be kept on a device, as a list for sw.js, offline.js and the Android app. Vercel runs this on each build: node offline.mjs
// offline.txt has a line for each file: its digest, bytes, type, group and path. The group is `page` for what every visit needs, or a map.
// build.txt says which list that is, and which version of the Android app there is (android/made.json).
// The pictures and clips are not here: pipeline/medialist.py puts a list of them next to them, with the same lines.
import { createHash } from 'node:crypto'; import fs from 'node:fs'; import path from 'node:path'; import vm from 'node:vm';
const TYPES = {'.html':'text/html', '.js':'text/javascript', '.css':'text/css', '.svg':'image/svg+xml', '.png':'image/png', '.webp':'image/webp', '.woff2':'font/woff2', '.webmanifest':'application/manifest+json', '.cfg':'text/plain'};
const PAGE = ['index.html', 'style.css', 'data.js', 'spots.js', 'callouts.js', 'scene.js', 'looks.js', 'offline.js', 'app.js', 'practice.cfg', 'manifest.webmanifest', 'models/players.js'];

export const bookOf = root => { const box = {window:{}}; vm.runInNewContext(fs.readFileSync(path.join(root, 'data.js'), 'utf8'), box); return box.window.OPENING_BOOK; };

/** The files of the site itself: [group, path]. The lighting page and its models are not for visitors. */
export function files(root, book = bookOf(root)) {
  const maps = Object.keys(book.maps).map(k => k.replace('de_', '')), dir = d => fs.readdirSync(path.join(root, d)).filter(f => TYPES[path.extname(f)]).map(f => `${d}/${f}`);
  const of = f => maps.find(m => new RegExp(`/${m}[-.]`).test(f)) || 'page';
  return [...PAGE.map(f => ['page', f]), ...['fonts', 'icons', 'assets', 'assets/outlines'].flatMap(dir).map(f => [of(f), f]), ...maps.flatMap(m => ['', '-light', '-unfold'].map(e => [m, `models/${m}${e}.js`]))];
}

/** `later` has other contents for some of them, for a test. */
export function listOf(root, media = '', later = {}) {
  const own = files(root).map(([group, f]) => { const b = Buffer.from(later['/' + f] ?? fs.readFileSync(path.join(root, f))); return [createHash('sha256').update(b).digest('hex'), b.length, TYPES[path.extname(f)], group, f === 'index.html' ? '/' : '/' + f].join(' '); });
  return own.join('\n') + '\n' + media;
}
export const buildOf = (root, list) => `${createHash('sha256').update(list).digest('hex').slice(0, 32)} ${JSON.parse(fs.readFileSync(path.join(root, 'android/made.json'), 'utf8')).version}\n`;

/** The list of the pictures and clips data.js asks for. Without it nobody could save a map, or would lose what they saved: so no list, no release. */
export async function mediaList(host) {
  if (!host) return '';
  for (let n = 0; ; n++) try { const r = await fetch(`${host}offline.txt`); if (!r.ok) throw Error(`${r.status}`); const t = await r.text(); if (!/^[0-9a-f]{32} \d+ \S+ \S+ https:/.test(t)) throw Error('not a list'); return t; }
  catch (e) { if (n === 2) throw Error(`${host}offline.txt: ${e.message}. Run python code/medialist.py for it (pipeline/README.md)`); await new Promise(k => setTimeout(k, 2000)); }
}

if (process.argv[1] && import.meta.filename === fs.realpathSync(process.argv[1])) {
  const root = import.meta.dirname, list = listOf(root, await mediaList(bookOf(root).media));
  fs.writeFileSync(path.join(root, 'offline.txt'), list); fs.writeFileSync(path.join(root, 'build.txt'), buildOf(root, list));
  console.log(`offline.txt: ${list.trim().split('\n').length} files`);
}
