"""List the pictures and clips of one version, for saving maps on a device (offline.mjs). Usage (from F:/cs2-data): python code/medialist.py <site folder> <version> [data.js] [--dry]
upload.py runs this at its end. Each line is the MD5, bytes, type, map and address of one file that data.js asks for; the list goes next to them, as <version>/offline.txt.
Name another data.js for a version that is not the one in <site folder>, like the one that is live."""
import concurrent.futures, json, os, pathlib, shutil, subprocess, sys, urllib.request
BUCKET, HOST, TYPES = 'cs2-media', 'https://cs2-media.chrisj.uk/', {'.webp': 'image/webp', '.mp4': 'video/mp4'}


def wanted(data):
    """The files the page asks for, map by map."""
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
    return list(dict.fromkeys(want))


def read(js): return json.loads(pathlib.Path(js).read_text('utf8').split('=', 1)[1].rstrip().rstrip(';'))


def size(ver, w, md5):
    """Asked of the host itself: the copy here may be of another version by now. Its ETag is the MD5."""
    q = urllib.request.Request(f'{HOST}{ver}/{w}', method='HEAD', headers={'User-Agent': 'Mozilla/5.0'})
    for n in range(4):
        try:
            with urllib.request.urlopen(q, timeout=30) as r:
                if r.headers['ETag'].strip('"') != md5: raise SystemExit(f'{w} on the host is not what was uploaded')
                return int(r.headers['Content-Length'])
        except OSError:
            if n == 3: raise


def send(ver, data, exe, dry=False):
    sums, want = json.loads((pathlib.Path('data') / f'uploaded_{ver}.json').read_text()), wanted(data)
    missing = [w for w in want if w not in sums]
    if missing: sys.exit(f'{len(missing)} files were never uploaded to {ver}, first: {missing[:5]}')
    with concurrent.futures.ThreadPoolExecutor(24) as pool: sizes = list(pool.map(lambda w: size(ver, w, sums[w]), want))
    out = pathlib.Path('data') / f'offline_{ver}.txt'
    out.write_text(''.join(f"{sums[w]} {n} {TYPES[pathlib.Path(w).suffix]} {w.split('/')[1]} {HOST}{ver}/{w}\n" for w, n in zip(want, sizes)), 'utf8', newline='\n')
    print(f'{out}: {len(want)} files, {sum(sizes) / 1e6:.0f} MB')
    if dry: return
    subprocess.run([*exe, 'r2', 'object', 'put', f'{BUCKET}/{ver}/offline.txt', '--remote', '--file', str(out), '--content-type', 'text/plain', '--cache-control', 'no-cache'], check=True, stdout=subprocess.DEVNULL)


def wrangler():
    exe = os.environ.get('WRANGLER') or shutil.which('wrangler') or sys.exit('wrangler not found: set WRANGLER to its .cmd file, or to its .js')
    return ['node', exe] if exe.endswith('.js') else [exe]


if __name__ == '__main__':
    named = [a for a in sys.argv[1:] if not a.startswith('--')]
    send(named[1], read(named[2] if len(named) > 2 else pathlib.Path(named[0]) / 'data.js'), wrangler(), '--dry' in sys.argv)
