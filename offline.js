// Keeps maps on this device. In a browser the files go into its storage, where sw.js answers the page from them, and come while the page is open.
// Inside the Android app (android/README.md) the app does all of that itself, and window.cs2App is how the page asks it to. Apps are older than the site, so what one lacks is not missed.
window.Offline = (() => {
  const app = window.cs2App || null, STORE = 'kept', HERE = location.origin + '/.kept/', LITTLE = 30e6;
  const installed = !app && (matchMedia('(display-mode: standalone)').matches || !!navigator.standalone), can = self === top && isSecureContext && (!!app || 'serviceWorker' in navigator && 'caches' in window);
  const note = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem(k)); if (v === null) localStorage.removeItem(k); else localStorage.setItem(k, JSON.stringify(v)); } catch { return null; } };
  const wanted = () => note('saved-maps') || [], text = async (u, o) => { const r = await fetch(u, {cache:'no-store', ...o}); if (!r.ok) throw Error(u + ' ' + r.status); return r.text(); };
  const now = {busy:false, done:0, total:0, end:'', stop:null, redo:false};
  let list = null, have = null, offer = null, build = '';

  const parse = t => { if (!/^[0-9a-f]{64} /.test(t)) throw Error('not a list'); return t.trim().split('\n').map(l => { const [sum, bytes, type, group, path] = l.split(' '); return {sum, bytes:+bytes, type, group, path}; }); };
  const once = items => [...new Map(items.map(i => [i.sum, i])).values()], sum = items => items.reduce((a, i) => a + i.bytes, 0);
  async function look() { // the site's list, or the one from before without a connection, and what is here already
    const c = await caches.has(STORE) ? await caches.open(STORE) : null; have ||= new Set((await c?.keys() || []).map(r => r.url.slice(HERE.length)));
    try { const b = await text('/build.txt'); if (b !== build || !list) { const t = await text('/offline.txt'); list = parse(t); list.text = t; list.build = build = b; } }
    catch (e) { if (!list) { const r = await c?.match(HERE + 'next') || await c?.match(HERE + 'now'); if (!r) throw e; list = parse(await r.text()); } }
  }
  const tell = () => navigator.serviceWorker.ready.then(r => r.active?.postMessage('lists'));
  const shaOf = async b => [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].map(v => v.toString(16).padStart(2, '0')).join('');

  /** Brings what is here in step with the site. With more than `most` bytes to fetch it fetches nothing. */
  async function run(most = Infinity, hands = 6) {
    if (now.busy) { now.redo = true; now.stop.abort(); return; }
    now.busy = true; now.end = ''; now.done = now.total = 0; let awake, again = true;
    try {
      do { now.redo = false; now.stop = new AbortController(); now.end = await navigator.locks.request(STORE, {ifAvailable:true}, lock => lock ? pass(most, hands).catch(e => { if (e.name !== 'Stale' || !again) throw e; again = false; now.redo = true; }) : 'ELSEWHERE'); } while (now.redo);
    } catch (e) { now.end = e.name === 'QuotaExceededError' ? 'FULL' : 'OFFLINE'; }
    finally { now.busy = false; awake?.release(); }
    async function pass(most, hands) {
      const { signal } = now.stop; await look(); if (!list.text) return 'OFFLINE';
      const c = await caches.open(STORE), maps = new Set(['page', ...wanted()]), all = once(list.filter(i => maps.has(i.group))), owed = all.filter(i => !have.has(i.sum)).sort((a, b) => (b.group === 'page') - (a.group === 'page'));
      now.total = sum(all); now.done = now.total - sum(owed); const missing = sum(owed); if (missing > most) return 'MORE';
      const { quota = Infinity, usage = 0 } = await navigator.storage?.estimate?.() || {}; if (quota - usage < missing * 1.05) return 'FULL';
      if (missing > LITTLE) awake ||= await navigator.wakeLock?.request('screen').catch(() => null); // a tablet that goes to sleep stops it
      if (owed.some(i => i.group === 'page')) { await c.put(HERE + 'next', new Response(list.text)); await tell(); }
      let n = 0, lost = 0; const ends = await Promise.allSettled(Array.from({length:hands}, async () => { while (n < owed.length && !signal.aborted) { const i = owed[n++];
        for (let tries = 0; ; tries++) try { await one(c, i, signal); break; } catch (e) { if (signal.aborted) return; if (tries === 3 || /Quota|Stale/.test(e.name)) { n = Infinity; throw e; } lost++; await new Promise(k => setTimeout(k, 1000 << tries)); } } }));
      if (signal.aborted) return 'HALTED'; const bad = ends.find(e => e.status === 'rejected'); if (bad) throw bad.reason;
      await c.put(HERE + 'now', new Response(list.text)); await c.put(HERE + 'build', new Response(list.build)); await c.delete(HERE + 'next'); await tell(); await tidy(c); return 'KEPT';
    }
  }
  async function one(c, i, signal) {
    const r = await fetch(i.path, {cache:'no-store', signal, mode:'cors', credentials:'omit'}); if (!r.ok) throw Error(`${i.path} ${r.status}`); const b = await r.blob();
    // the site may have been released again since the list was read
    if (i.path[0] === '/' ? await shaOf(await b.arrayBuffer()) !== i.sum : b.size !== i.bytes) throw Object.assign(Error(i.path + ' is not what the list says'), {name:'Stale'});
    await c.put(HERE + i.sum, new Response(b, {headers:{'content-type':i.type}})); have.add(i.sum); now.done += i.bytes;
  }
  async function tidy(c) { // what no wanted map has any more
    const maps = new Set(['page', ...wanted()]), keep = new Set(list.filter(i => maps.has(i.group)).map(i => i.sum)); for (const s of [...have]) if (/^[0-9a-f]{32,}$/.test(s) && !keep.has(s)) { await c.delete(HERE + s); have.delete(s); }
  }
  const begin = () => navigator.serviceWorker.register('/sw.js');

  const own = {
    async state() {
      await look(); const groups = {}, seen = new Set();
      for (const i of list) { if (seen.has(i.group + i.sum)) continue; seen.add(i.group + i.sum); const g = groups[i.group] ||= [0, 0]; g[1] += i.bytes; if (have.has(i.sum)) g[0] += i.bytes; }
      return {groups, wanted:wanted(), busy:now.busy, done:now.done, total:now.total, end:now.end};
    },
    async want(maps) { note('saved-maps', [...new Set([...wanted(), ...maps])]); await begin(); navigator.storage?.persist?.().catch(() => {}); run(); },
    async drop(maps) {
      const left = wanted().filter(m => !maps.includes(m)); note('saved-maps', left.length ? left : null); now.stop?.abort(); while (now.busy) await new Promise(k => setTimeout(k, 50));
      await look(); await tidy(await caches.open(STORE)); if (left.length) return run(); if (!installed) { await (await navigator.serviceWorker.getRegistration())?.unregister(); await caches.delete(STORE); have = null; }
    },
    async quit() { const { groups } = await own.state(); const left = wanted().filter(m => groups[m]?.[0] === groups[m]?.[1]); note('saved-maps', left.length ? left : null); now.stop?.abort(); },
    /** The map is drawn and nobody waits for anything: now what is new can come, a little at a time. */
    async sync() {
      if (!installed && !wanted().length) return; await begin(); const net = navigator.connection; if (!navigator.onLine || net?.saveData || net?.type === 'cellular') return; run(Infinity, 2);
    },
  };
  const theirs = app && { state:async () => JSON.parse(app.state()), want:async maps => app.want(maps.join()), drop:async maps => app.drop(maps.join()), quit:async () => app.quit(), sync:async () => app.sync() };

  /** The version of the Android app the site has, if it is later than the one around this page. */
  const newest = async () => +(await text('/build.txt')).split(' ')[1], later = async () => { const v = await newest(); return v > app.version() ? v : 0; };
  const update = v => new Promise((k, x) => { addEventListener('cs2update', e => e.detail ? k() : x(Error('not installed')), {once:true}); app.update(v); });

  if (app) { const t = document.querySelector('meta[name=theme-color]'), say = () => app.color(t.content); say(); new MutationObserver(say).observe(t, {attributes:true}); }
  addEventListener('beforeinstallprompt', e => { e.preventDefault(); offer = e; dispatchEvent(new Event('offer')); });
  if (installed) { let left = 0, first; text('/build.txt').then(b => first = b, () => {}); document.addEventListener('visibilitychange', async () => { // it can stay open for days
    if (document.hidden) return left = Date.now(); if (Date.now() - left > 6e5 && first && await text('/build.txt').catch(() => first) !== first) location.reload(); }); }

  return {can, app, installed, newest, later, update, ...(theirs || own), get offer() { return offer; }, async install() { const e = offer; offer = null; e.prompt(); return (await e.userChoice).outcome === 'accepted'; }};
})();
