"""Put the site's pictures and clips on Cloudflare R2. Usage (from F:/cs2-data): python code/upload.py <site folder> <version> [--dry]
Sign in once first with `wrangler login`. Files go under <version>/, so a new set never clashes with cached old ones.
Uploads only what changed since the last run for that version, then prints the MEDIA address to give publish.py."""
import collections, hashlib, json, mimetypes, os, pathlib, re, shutil, subprocess, sys, time
BUCKET, HOST = 'cs2-media', 'https://cs2-media.chrisj.uk/'
site, ver = pathlib.Path(sys.argv[1]), sys.argv[2]
assert re.fullmatch(r'[a-z0-9-]+', ver), 'version: lower-case letters, digits and dashes'
exe = os.environ.get('WRANGLER') or shutil.which('wrangler') or sys.exit('wrangler not found: set WRANGLER to its .cmd file')
data = json.loads((site / 'data.js').read_text('utf8').split('=', 1)[1].rstrip().rstrip(';'))
# only files the page asks for: no lineup is uploaded that data.js does not publish
want = []
for mk, M in data['maps'].items():
    m = mk[3:]
    for l in M['lineups']:
        want.append(f"img/{m}/{l['id']}.webp")
        if l.get('standpic'): want.append(f"img/{m}/{l['id']}-stand.webp")
        if l.get('groundpic'): want.append(f"img/{m}/{l['id']}-ground.webp")
        if l['clip']: want.append(f"clips/{m}/{l['id']}.mp4")
    for sd, side in M['sides'].items():
        for p in side['pos'] + side.get('extra', []):          # the extra spots are numbered too, and come up with the other buys
            want += [f"img/{m}/{p.get('pic') or 'pos-%s-%s' % (sd, p['c'])}-{v}.webp" for v in ('view', 'stand') if p.get('pics') is not False]
            if p['clip']: want.append(f"clips/{m}/{p.get('pic') or 'pos-%s-%s' % (sd, p['c'])}-view.mp4")
        for h in [h for v in [side, *side.get('buys', {}).values()] for h in v.get('holds', [])]:          # the faded dots: one picture for each usual view
            want += [f"img/{m}/hold-{h.get('pic') or '%s-%s-%s_%s' % (sd, h['when'], h['x'], h['y'])}-view{k + 1 if k else ''}.webp" for k in range(len(h.get('views', [])))]
missing = [w for w in want if not (site / w).exists()]
if missing: sys.exit(f'{len(missing)} files are missing, first: {missing[:5]}')
state = pathlib.Path('data') / f'uploaded_{ver}.json'
done = json.loads(state.read_text()) if state.exists() else {}
sums = {w: hashlib.md5((site / w).read_bytes()).hexdigest() for w in want}
todo = [w for w in want if done.get(w) != sums[w]]
mb = lambda ws: sum((site / w).stat().st_size for w in ws) / 1e6
print(f'{len(want)} files, {mb(want):.0f} MB; to upload {len(todo)}, {mb(todo):.0f} MB')
if '--dry' in sys.argv: sys.exit()
kinds = collections.defaultdict(list)
for w in todo: kinds[mimetypes.types_map.get(pathlib.Path(w).suffix, {'.webp': 'image/webp'}.get(pathlib.Path(w).suffix))].append(w)
BATCH, EVERY = 200, 56      # Cloudflare takes 1,200 requests in five minutes per account; stay a little under
for kind, ws in kinds.items():
    for i in range(0, len(ws), BATCH):
        part = ws[i:i + BATCH]; lst = pathlib.Path('data') / 'upload_part.json'
        lst.write_text(json.dumps([{'key': f'{ver}/{w}', 'file': str((site / w).resolve())} for w in part]))
        for attempt in range(4):
            began = time.time()
            r = subprocess.run([exe, 'r2', 'bulk', 'put', BUCKET, '--remote', '-f', str(lst), '--content-type', kind, '--cache-control', 'public, max-age=31536000, immutable'], capture_output=True, text=True, encoding='utf8', errors='replace')
            if not r.returncode: break
            if '429' not in r.stdout + r.stderr or attempt == 3: sys.exit(f'upload stopped at {kind} {i}:\n{r.stdout[-300:]}{r.stderr[-800:]}')
            print('asked to slow down, waiting five minutes', flush=True); time.sleep(300)
        done.update({w: sums[w] for w in part}); state.write_text(json.dumps(done)); print(kind, i + len(part), 'of', len(ws), flush=True)
        time.sleep(max(0, EVERY - (time.time() - began)))
print(f'MEDIA={HOST}{ver}/')
