// Waits until a published copy serves exactly the files here: node published.mjs https://… [minutes]
import fs from 'node:fs'; import path from 'node:path'; import { execFileSync } from 'node:child_process';
const [url, minutes = 10] = process.argv.slice(2), ROOT = path.resolve(import.meta.dirname, '..'), end = Date.now() + minutes * 60_000;
const files = execFileSync('git', ['ls-files', '--', ':(glob)*.html', ':(glob)*.js', ':(glob)*.css', ':(glob)models/*.js'], {cwd:ROOT, encoding:'utf8'}).split('\n').filter(Boolean);
const text = b => Buffer.from(b).toString('latin1').replace(/\r\n/g, '\n');
const same = async f => { const r = await fetch(`${url}/${f === 'index.html' ? '' : f}`, {cache:'no-store', signal:AbortSignal.timeout(30_000)}); return r.ok && text(await r.arrayBuffer()) === text(fs.readFileSync(path.join(ROOT, f))); };
for (let left = files; ;) {
  const ok = await Promise.all(left.map(f => same(f).catch(() => false))); left = left.filter((f, i) => !ok[i]);
  if (!left.length) { console.log(`${url} serves all ${files.length} files of this version.`); break; }
  if (Date.now() > end) { console.error(`Still different after ${minutes} minutes: ${left.join(', ')}`); process.exit(1); }
  console.log('Waiting for', left.join(', ')); await new Promise(k => setTimeout(k, 10_000));
}
