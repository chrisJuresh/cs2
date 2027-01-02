"""The uncompressed twins (keep.py) of what was cut before keep.py existed, or whose twin went missing: cut it from its recording again.
Usage (from F:/cs2-data): python code/twins.py <site> [workers] [part of a name]
A twin counts only if what comes out compressed is the same as the file on the site, picture for picture. So it can't be of another take, and it doesn't matter which recording is tried first."""
import sys, os, json, io, itertools, hashlib, pathlib, subprocess, shutil, threading, collections, time; sys.path.insert(0, str(pathlib.Path(__file__).parent))
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
import keep, medialist, sync
C = 'data/capture/'; FF = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-threads', '2']; LOCK = threading.RLock()
DOORED = 20          # clips with a door's opening shot were compressed twice before keep.py and are now made from the uncompressed one, so they come out a little different. The plain clip under them must be the same
read = lambda f, other=None: json.load(open(f, encoding='utf8')) if os.path.exists(f) else other
def t0(tag): f = f'{C}{tag}_t0.json'; return read(f) if os.path.exists(f) else sync.cached(tag)
def still(tag, t): return subprocess.run([*FF, '-ss', f'{t:.3f}', '-i', f'{C}{tag}.mkv', '-frames:v', '1', '-vf', 'scale=1280:720:flags=lanczos', '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True).stdout
def frames(f, n=1 << 22):
    """a clip's pictures, a few at a time: whole clips side by side took gigabytes"""
    p = subprocess.Popen([*FF, '-i', f, '-fps_mode', 'passthrough', '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-'], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        while x := p.stdout.read(n): yield x
        if p.wait(): raise RuntimeError(f'could not read all of {f}')
    finally: p.kill(); p.stdout.close(); p.wait()
def same(a, b, most=1.5):
    """the same pictures: exactly, or but for a rounding here and there where the encoder was another build"""
    if open(a, 'rb').read() == open(b, 'rb').read(): return True
    off = size = 0
    for p, q in itertools.zip_longest(*[frames(x) if x.endswith('.mp4') else [np.asarray(Image.open(x).convert('RGB')).tobytes()] for x in (a, b)], fillvalue=b''):
        if len(p) != len(q): return False          # more pictures in one than in the other
        size += len(p)
        if p != q: d = np.frombuffer(p, np.uint8).astype(np.int16) - np.frombuffer(q, np.uint8); off += int(np.sum(d.astype(np.int32) ** 2, dtype=np.int64))
    return size > 0 and off / size < most
class Logs:
    """every take of everything, newest first"""
    def __init__(s):
        s.of = collections.defaultdict(list); L = [(f.stat().st_mtime, f.name[:-9]) for f in os.scandir(C) if f.name.endswith('_log.json')]; films = {f.name[:-4] for f in os.scandir(C) if f.name.endswith('.mkv')}
        for _, tag in sorted(L, reverse=True):
            if tag in films:
                for e in read(f'{C}{tag}_log.json', []):
                    if isinstance(e, dict) and 'id' in e: s.of[e['id'].split('@')[0]].append((tag, e))
def part_of(f, end, **swap):
    """a script's functions without the work it does when run"""
    s = (pathlib.Path(__file__).parent / f).read_text('utf8').split(end)[0]
    for a, b in swap.values(): assert a in s, (f, a); s = s.replace(a, b)
    return s
def positions(tag, m, T, made={}):
    with LOCK:
        if (tag, T) not in made: g = {'__name__': 'twins'}; was = sys.argv; sys.argv = ['cut_pos.py', m, T, tag]; exec(part_of('cut_pos.py', '\nPICK={}'), g); sys.argv = was; g.update(PICK={}, pop=[]); made[tag, T] = g
        return made[tag, T]
def tries(w, logs, best, plain, cutof, T):
    """ways this file may have been made: each writes it into folder T"""
    import cut
    _, m, n = w.split('/'); n = n.rsplit('.', 1)[0]; clip = w.endswith('.mp4'); f = f'{T}/{w}'
    def shot(tag, t, q): raw = still(tag, t); raw and keep.picture(Image.open(io.BytesIO(raw)).convert('RGB'), f, q)
    if n.startswith('hold-'):
        for tag, e in logs.of.get(n[5:], []):
            if 't' in e: yield lambda: shot(tag, e['t'] - t0(tag), 72)
    elif n.startswith('pos-'):
        base, v = n.rsplit('-', 1)
        for tag, e in logs.of.get(base, []):
            if f'pos_{m}' not in tag or 'still' not in e: continue
            if v == 'stand':
                if 'stand' in e: yield lambda: shot(tag, e['stand'] - t0(tag), 68)
                continue
            def ring(e=e): g = positions(tag, m, T); g['PICK'].pop(base, 0); g['redo'].clear(); g['one'](e)
            yield ring
            yield lambda: ring({k: v for k, v in e.items() if k != 'empty'})          # picked by eye where the script thought the enemy was hidden
            if not clip: yield lambda: shot(tag, e['still'] - t0(tag), 68)          # plainpos.py: no ring round the enemy
    elif n.endswith(('-stand', '-ground')):
        i, k = n.rsplit('-', 1)
        for tag, e in logs.of.get(i, []):
            if 't' in e and 'aim' not in e and k in tag:
                for back in (0, .1, .25): yield lambda: shot(tag, e['t'] - t0(tag) - back, 66)
    else:
        L = [(tag, e) for tag, e in logs.of.get(n, []) if 'aim' in e]; fits = lambda e, b: b and e.get('alt') == b.get('alt') and e.get('miss', 9999) == b['miss']; b, p = best.get(n), plain.get(n)
        L.sort(key=lambda x: not (b and x[0] == b['tag'] and fits(x[1], b) or not clip and p and x[0] == p['tag'] and fits(x[1], p)))
        if clip and n in cutof: L = [(tag, e) for tag, e in L if tag == cutof[n][0] and fits(e, dict(zip(('tag', 'alt', 'miss'), cutof[n])))]          # recut.py wrote down which take it used
        doored = os.path.exists(f'{C}plainclips/{n}.mp4.json')
        for tag, e in L:
            if not clip: yield lambda: shot(tag, e['aim'] + .3 - t0(tag), 66)
            elif 'end' in e:
                def film(): cut.GOOD[n] = True; x = cut.cut((e, t0(tag), f'{C}{tag}.mkv', T, m)); assert not x[3], x[3]
                if not doored: yield film
                for dt, d in logs.of.get(n, []):          # with the door's opening shot in front
                    if doored and 'go' in d and 'need' in d:
                        def door():
                            film(); assert same(f, f'{C}plainclips/{n}.mp4'), 'another take'; g = {'__name__': 'twins'}; exec(part_of('doorcut.py', "\nif __name__", to=('data/capture/plainclips', f'{T}/plainclips')), g); x = g['one'](d, f'{C}{dt}.mkv', t0(dt), T); assert x[1] == 'ok', x
                        yield door
def main(site, workers=3, part=''):
    data = medialist.read(f'{site}/data.js'); L = [w for w in medialist.wanted(data) if part in w and not keep.fresh(f'{site}/{w}')]; logs = Logs(); best = read(C + 'results.json'); plain = read(C + 'plain.json', {}); cutof = read(f'{C}recut_{os.path.basename(site)}.json', {}); t = time.time(); lost = []
    L.sort(key=lambda w: (not w.endswith('.mp4'), best.get(w.split('/')[-1].split('.')[0], {}).get('tag', ''), w)); print('twins to make', len(L), 'takes known', sum(map(len, logs.of.values())), flush=True)
    def also(w, T):
        """cutting a lineup's clip makes its aim picture too"""
        v = w.replace('clips/', 'img/').replace('.mp4', '.webp')
        if v != w and os.path.exists(f'{T}/clean/{v}') and os.path.exists(f'{site}/{v}') and not keep.fresh(f'{site}/{v}') and same(f'{T}/{v}', f'{site}/{v}'): os.replace(f'{T}/clean/{v}', keep.clean(f'{site}/{v}'))
    def one(w):
        if keep.fresh(f'{site}/{w}'): return w, 0, ''
        T = f'{site}/clean/.try/{os.getpid()}/{threading.get_ident()}'; why = []; began = time.time()
        for d in (f'{T}/img/{w.split("/")[1]}', f'{T}/clips/{w.split("/")[1]}'): os.makedirs(d, exist_ok=True)
        for n, go in enumerate(tries(w, logs, best, plain, cutof, T)):
            try:
                for f in (f'{T}/{w}', f'{T}/clean/{w}'): os.path.exists(f) and os.remove(f)
                go()
                if os.path.exists(f'{T}/clean/{w}') and same(f'{T}/{w}', f'{site}/{w}', DOORED if os.path.exists(f'{C}plainclips/{w.split("/")[-1]}.json') else 1.5): os.replace(f'{T}/clean/{w}', keep.clean(f'{site}/{w}')); also(w, T); os.environ.get('SAY') and print(f'{w} try {n + 1}, {time.time() - began:.1f}s', flush=True); return w, n, ''
                why.append('differs')
            except Exception as x: why.append(f'{type(x).__name__}: {str(x)[:120]}')
        return w, None, str(collections.Counter(why).most_common(3))
    with ThreadPoolExecutor(workers) as ex:
        for k, (w, n, why) in enumerate(ex.map(one, L), 1):
            if n is None: lost.append(w); print('NO TWIN', w, why, flush=True)
            if k % 25 == 0 or k == len(L): print(f'{k} of {len(L)}, {time.time() - t:.0f}s, without {len(lost)}', flush=True)
    shutil.rmtree(f'{site}/clean/.try/{os.getpid()}', ignore_errors=True); return not lost
if __name__ == '__main__': a = sys.argv[1:]; sys.exit(0 if main(a[0].rstrip('/\\'), int(a[1]) if len(a) > 1 else 3, a[2] if len(a) > 2 else '') else 1)
