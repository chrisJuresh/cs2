"""Put the site's pictures and clips on Cloudflare R2. Usage (from F:/cs2-data): python code/upload.py <site folder> <version> [--dry]
Sign in once first with `wrangler login`. Files go under <version>/, so a new set never clashes with cached old ones.
Only marked files go up: run fingerprint.py mark <site folder> first. Uploads only what changed since the last run for that version, then prints the MEDIA address to give publish.py."""
import collections, hashlib, json, mimetypes, os, pathlib, re, shutil, subprocess, sys, time
import medialist
BUCKET, HOST = 'cs2-media', 'https://cs2-media.chrisj.uk/'
site, ver = pathlib.Path(sys.argv[1]), sys.argv[2]
assert re.fullmatch(r'[a-z0-9-]+', ver), 'version: lower-case letters, digits and dashes'
exe = os.environ.get('WRANGLER') or shutil.which('wrangler') or sys.exit('wrangler not found: set WRANGLER to its .cmd file')
data = json.loads((site / 'data.js').read_text('utf8').split('=', 1)[1].rstrip().rstrip(';'))
# only files the page asks for: no lineup is uploaded that data.js does not publish
want = medialist.wanted(data)
missing = [w for w in want if not (site / w).exists()]
if missing: sys.exit(f'{len(missing)} files are missing, first: {missing[:5]}')
# the copies with the hidden marks (fingerprint.py), and nothing without them
shown = site / 'marked'; has = json.loads((shown / 'state.json').read_text()) if (shown / 'state.json').exists() else {}; at = lambda w: [(site / w).stat().st_mtime_ns, (site / w).stat().st_size]
now = int(re.search(r'^VERSION = (\d+)', pathlib.Path(__file__).with_name('fingerprint.py').read_text('utf8'), re.M)[1])          # marked with today's settings, not older ones
bare = [w for w in want if w not in has or has[w]['v'] != now or has[w]['of'] != at(w) or not (shown / w).exists()]
if bare: sys.exit(f'{len(bare)} files are not marked yet, first: {bare[:5]}\nRun: ~/Desktop/landing/private/venv/Scripts/python.exe code/fingerprint.py mark {site}')
state = pathlib.Path('data') / f'uploaded_{ver}.json'
done = json.loads(state.read_text()) if state.exists() else {}
sums = {w: hashlib.md5((shown / w).read_bytes()).hexdigest() for w in want}
todo = [w for w in want if done.get(w) != sums[w]]
mb = lambda ws: sum((shown / w).stat().st_size for w in ws) / 1e6
print(f'{len(want)} files, {mb(want):.0f} MB; to upload {len(todo)}, {mb(todo):.0f} MB')
if '--dry' in sys.argv: sys.exit()
kinds = collections.defaultdict(list)
for w in todo: kinds[mimetypes.types_map.get(pathlib.Path(w).suffix, {'.webp': 'image/webp'}.get(pathlib.Path(w).suffix))].append(w)
BATCH, EVERY = 200, 56      # Cloudflare takes 1,200 requests in five minutes per account; stay a little under
for kind, ws in kinds.items():
    for i in range(0, len(ws), BATCH):
        part = ws[i:i + BATCH]; lst = pathlib.Path('data') / 'upload_part.json'
        lst.write_text(json.dumps([{'key': f'{ver}/{w}', 'file': str((shown / w).resolve())} for w in part]))
        for attempt in range(4):
            began = time.time()
            r = subprocess.run([exe, 'r2', 'bulk', 'put', BUCKET, '--remote', '-f', str(lst), '--content-type', kind, '--cache-control', 'public, max-age=31536000, immutable'], capture_output=True, text=True, encoding='utf8', errors='replace')
            if not r.returncode: break
            said = r.stdout + r.stderr
            if '401: Unauthorized' in said and not attempt: print('the sign-in ran out on the way, once more with a new one', flush=True); continue          # it lasts an hour, and wrangler only renews it as it starts
            if '429' not in said or attempt == 3: sys.exit(f'upload stopped at {kind} {i}:\n{r.stdout[-300:]}{r.stderr[-800:]}')
            print('asked to slow down, waiting five minutes', flush=True); time.sleep(300)
        done.update({w: sums[w] for w in part}); state.write_text(json.dumps(done)); print(kind, i + len(part), 'of', len(ws), flush=True)
        time.sleep(max(0, EVERY - (time.time() - began)))
# a hash of the uncompressed originals: in git it has a date, and it says nothing until the list is shown
proof = json.dumps({w: has[w]['twin'] for w in sorted(want)}, indent=0).encode(); kept = pathlib.Path('data') / 'commitments' / f'{ver}-{hashlib.sha256(proof).hexdigest()[:12]}.json'; kept.parent.mkdir(exist_ok=True); kept.write_bytes(proof)
print('add to pipeline/commitments.txt:', time.strftime('%Y-%m-%d'), ver, hashlib.sha256(proof).hexdigest())
medialist.send(ver, data, medialist.wrangler())          # for saving maps on a device; the site is not released without it
print(f'MEDIA={HOST}{ver}/')
