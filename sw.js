// Answers the page from what offline.js has saved on this device. Only for those who saved a map or installed the site: everybody else has no worker.
// Each file is kept under its digest (offline.mjs). `now` is the list of the last build whose own files are all here, `next` a later one that still misses some.
const ORIGIN = self.location.origin, HERE = ORIGIN + '/.kept/', STORE = 'kept', PATIENCE = 1200;
let lists;
const parse = text => new Map(text.trim().split('\n').map(l => { const [sum, bytes, type, group, path] = l.split(' '); return [path[0] === '/' ? ORIGIN + path : path, {sum, type, group}]; }));
const store = () => caches.open(STORE), saved = async name => { const r = await (await store()).match(HERE + name); return r ? parse(await r.text()) : null; };
const load = () => lists ||= (async () => ({now:await saved('now'), next:await saved('next')}))();
const whole = async list => { const c = await store(), all = await Promise.all([...list.values()].filter(i => i.group === 'page').map(i => c.match(HERE + i.sum))); return all.every(Boolean); };

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('message', e => { if (e.data === 'lists') { lists = null; e.waitUntil(load()); } });

/** The site's newest build where it says so soon enough, or what is here. */
async function ready() {
  const l = await load(), c = await store();
  try {
    const signal = AbortSignal.timeout(PATIENCE), build = await (await fetch('/build.txt', {cache:'no-store', signal})).text(), was = await c.match(HERE + 'build');
    if (was && await was.text() === build) return;
    const r = await fetch('/offline.txt', {cache:'no-store', signal}), text = await r.text(); if (!r.ok || !/^[0-9a-f]{64} /.test(text)) throw 0;
    const list = parse(text), all = await whole(list); await c.put(HERE + (all ? 'now' : 'next'), new Response(text)); if (all) await c.delete(HERE + 'next'); await c.put(HERE + 'build', new Response(build));
    lists = Promise.resolve(all ? {now:list, next:null} : {now:l.now, next:list});
  } catch { // no connection: what `next` misses cannot be had, and half of each would be a broken page
    if (!l.next) return; if (await whole(l.next)) l.now = l.next; l.next = null;
  }
}

async function answer(request) {
  const url = request.url.split(/[?#]/)[0].replace(/\/index\.html$/, '/'); if (request.mode === 'navigate') await ready();
  const l = await load(), item = (l.next || l.now)?.get(url), hit = item && await (await store()).match(HERE + item.sum); if (!hit) return fetch(request);
  const range = /^bytes=(\d+)-(\d*)$/.exec(request.headers.get('range') || ''); if (!range) return hit;
  const all = await hit.blob(), from = +range[1], to = Math.min(range[2] ? +range[2] : Infinity, all.size - 1); if (from > to) return new Response(null, {status:416, headers:{'content-range':`bytes */${all.size}`}});
  return new Response(all.slice(from, to + 1), {status:206, headers:{'content-type':item.type, 'content-length':to - from + 1, 'content-range':`bytes ${from}-${to}/${all.size}`, 'accept-ranges':'bytes'}});
}
self.addEventListener('fetch', e => {
  const {request} = e, u = new URL(request.url); if (request.method !== 'GET' || request.mode === 'navigate' && !/^\/(index\.html)?$/.test(u.pathname)) return;
  if (request.cache === 'no-store') return; // offline.js, fetching what is newer
  if (u.origin === ORIGIN ? /^\/(build|offline)\.txt$|^\/sw\.js$|^\/api\//.test(u.pathname) : !/\.(webp|mp4)$/.test(u.pathname)) return;
  e.respondWith(answer(request));
});
