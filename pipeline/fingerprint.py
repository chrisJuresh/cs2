"""Hidden marks in every picture and clip, so a copy can be told from anybody else's. The methods and the key are chrisJuresh/landing's.
Usage (from F:/cs2-data, with landing's Python, ~/Desktop/landing/private/venv/Scripts/python.exe):
    fingerprint.py mark <site> [workers] [part of a name]    what upload.py would upload -> <site>/marked/
    fingerprint.py check <site> <picture or clip> [...]      is this one of ours, and which one? A screenshot, a crop or an edit will do
Two marks, neither of them visible:
    Pixel Seal: Meta's open watermark. Its 256 bits say whose it is and anybody can read them (landing's pixelseal.py). By chance 128 agree.
    The site pattern: lighter and darker specks that only the key can predict, different for every picture and clip (landing's trace.py). 6 standard deviations do not happen by chance.
No quality is lost: the marks go into the uncompressed twin that keep.py put in <site>/clean/, which is then compressed once, as the unmarked one was, with enough more room
that it comes out at least as close to the uncompressed one as <site>'s own copy is (PSNR and SSIM, and VMAF for clips), or so close that no difference could be seen (SAME)."""
import sys, os, io, json, math, re, hashlib, pathlib, subprocess, threading, time
LANDING = pathlib.Path(os.environ.get('LANDING') or pathlib.Path.home() / 'Desktop' / 'landing'); sys.dont_write_bytecode = True; sys.path[:0] = [str(LANDING / 'pipeline'), str(pathlib.Path(__file__).parent)]
import numpy as np, cv2
from PIL import Image
from concurrent.futures import ThreadPoolExecutor
VERSION = 1                                # change it when the marks change: everything is marked again
SEAL = .16                                 # Pixel Seal's strength, landing's own
SECRET = dict(img=.7, clips=.5)            # the site pattern's: 1 is landing's
EDGE = dict(img=1280, clips=640)           # the width the site pattern is laid out on, 6 to a speck: coarser in clips, which are compressed harder
EVERY = 30                                 # Pixel Seal looks at one picture a second of a clip, and at the first after a cut
TRY = dict(img=(74, 78, 82, 86, 90), clips=(28, 27, 26, 25, 24, 23, 22))
SAME = 50                                  # dB: on average less than one level of 255 out
LUMA = np.float32([.299, .587, .114]); SAY = 'Copyright Chris Juresh, cs2.chrisj.uk. All rights reserved.'
name = lambda w: w.rsplit('.', 1)[0]; kind = lambda w: w.split('/')[0]
stamp = lambda f: [f.stat().st_mtime_ns, f.stat().st_size]
ONE = threading.Lock()
def key():
    import trace
    return trace.derive(trace.master(), 'cs2')
def pattern(k, w, W, H):
    import trace
    s = max(W, H) / EDGE[kind(w)]; nx, ny = (math.ceil(round(v / s) / trace.STEP) for v in (W, H)); c = trace.coins(k, 'site', name(w), nx * ny).reshape(ny, nx).astype(np.float32) * 2 - 1
    return cv2.resize(c, (round(nx * trace.STEP * s), round(ny * trace.STEP * s)), interpolation=cv2.INTER_CUBIC)[:H, :W]
def loud(y, s=16):
    """how much a speck may add, in levels of 255: a quarter in a clear sky, one where there is enough going on to hide it"""
    m = cv2.boxFilter(y, -1, (s, s)); return np.minimum(36, 7 + 2.2 * np.sqrt(np.maximum(0, cv2.boxFilter(y * y, -1, (s, s)) - m * m))) * .0336
def network():
    """landing's Pixel Seal, from a copy of its file with only the part that is used where there is one (a quarter of the size, half the memory, the same marks)"""
    import pixelseal
    f = pathlib.Path('models/pixelseal-slim.pth').resolve()
    if f.exists() and not hasattr(pixelseal, 'slim'):
        import contextlib, library; repo = library.PRIVATE / 'videoseal'; sys.path.insert(0, str(repo)); from videoseal.utils.cfg import setup_model_from_checkpoint
        with contextlib.chdir(repo), open(os.devnull, 'w') as none, contextlib.redirect_stdout(none): pixelseal.slim = setup_model_from_checkpoint(str(f)).eval()
        pixelseal.model = lambda: pixelseal.slim
    return pixelseal.model()
def seal(n, rgb, shape):
    """what Pixel Seal adds to the n pictures of one shot at full strength, in levels of 255: it is the same for all three colours. rgb(k) is picture k"""
    import torch, torch.nn.functional as F, pixelseal
    how = dict(mode='bilinear', align_corners=False, antialias=True)
    with torch.inference_mode():
        x = torch.from_numpy(np.stack([rgb(k) for k in range(0, n, EVERY)]).astype(np.float32) / 255).permute(0, 3, 1, 2)
        with ONE: net = network(); p = net.embedder(net.rgb2yuv(F.interpolate(x, size=(net.img_size,) * 2, **how))[:, :1], torch.from_numpy(pixelseal.BITS)[None].repeat(len(x), 1))
        p = F.interpolate(p, size=shape, **how)
        for k in range(n): yield (net.attenuation.heatmaps(torch.from_numpy(rgb(k).astype(np.float32) / 255).permute(2, 0, 1)[None]) * p[k // EVERY:k // EVERY + 1])[0].mean(0).numpy() * 255
psnr = lambda a, b: 10 * math.log10(65025 / max(float(np.mean((a.astype(np.float32) - b) ** 2)), 1e-9))
def ssim(a, b):
    a, b = a.astype(np.float32), b.astype(np.float32); g = lambda x: cv2.GaussianBlur(x, (11, 11), 1.5); p, q = g(a), g(b)
    return float(((2 * p * q + 6.5) * (2 * (g(a * b) - p * q) + 58.5) / ((p * p + q * q + 6.5) * (g(a * a) - p * p + g(b * b) - q * q + 58.5))).mean())
def vmaf(f, clean):
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', str(f), '-i', str(clean), '-lavfi', '[0:v]setpts=N/30/TB[a];[1:v]setpts=N/30/TB[b];[a][b]libvmaf=n_threads=2', '-fps_mode', 'passthrough', '-f', 'null', '-'], capture_output=True, text=True, errors='replace').stderr; m = re.search(r'VMAF score: ([\d.]+)', r)
    if not m: raise RuntimeError('VMAF: ' + r[-300:])
    return float(m[1])
def watch(f):
    """a clip's pictures as Y, U and V in one, with their times"""
    import av
    with av.open(str(f)) as c: s = c.streams.video[0]; s.thread_type = 'AUTO'; L = [(x.to_ndarray(), x.pts) for x in c.decode(s)]; q = s.codec_context; return np.stack([a for a, _ in L]), [t for _, t in L], s.time_base, {k: getattr(q, k) for k in ('color_range', 'colorspace', 'color_primaries', 'color_trc')}
def film(f, yuv, when, base, colour, crf):
    """as cut.py compresses them: same encoder and settings, same times"""
    import av
    with av.open(str(f), 'w', format='mp4', options=dict(movflags='+faststart')) as c:
        c.metadata['copyright'] = SAY; s = c.add_stream('libx264', rate=30, options=dict(preset='slow', crf=str(crf), profile='high')); s.height, s.width = yuv.shape[1] * 2 // 3, yuv.shape[2]; s.pix_fmt = 'yuv420p'; q = s.codec_context; q.time_base = base; q.thread_count = 2
        for k, v in colour.items(): setattr(q, k, v)
        for a, t in zip(yuv, when): x = av.VideoFrame.from_ndarray(a, format='yuv420p'); x.pts, x.time_base = t, base; c.mux(s.encode(x))
        c.mux(s.encode())
def good(new, old): return all(a >= b for a, b in zip(new, old)) or new[0] >= SAME
def clip(site, w, k, to):
    Z, when, base, colour = watch(site / 'clean' / w); n, H, W = len(Z), Z.shape[1] * 2 // 3, Z.shape[2]; Y = Z[:, :H]; some = range(0, n, max(1, n // 24))
    near = lambda V: (psnr(V[:, :H], Y), float(np.mean([ssim(V[j, :H], Y[j]) for j in some])))
    V = watch(site / w)[0]
    if V.shape != Z.shape or min(psnr(V[j, :H], Y[j]) for j in some) < 22: raise RuntimeError('the uncompressed twin is of something else')
    old = near(V); del V; was = vmaf(site / w, site / 'clean' / w)
    cuts = [0, *[j for j in range(1, n) if cv2.absdiff(Y[j], Y[j - 1]).mean() > 25], n]; P = pattern(k, w, W, H); fine = np.random.default_rng(0).random((H, W), np.float32)
    D = np.empty((n, H, W), np.float16)
    for a, b in zip(cuts, cuts[1:]):
        for j, d in enumerate(seal(b - a, lambda q: cv2.cvtColor(Z[a + q], cv2.COLOR_YUV2RGB_I420), (H, W)), a): D[j] = d
    for weak in (1, .5):
        X = Z.copy()
        for j in range(n): y = Y[j].astype(np.float32); X[j, :H] = np.floor(y + weak * (SEAL * D[j] + SECRET['clips'] * P * loud(y)) * (219 / 255) + fine).clip(16, 235)          # clips keep brightness in 16 to 235; colour is left as it is
        for crf in TRY['clips']:
            film(to, X, when, base, colour, crf); V = watch(to)[0]; new = near(V)
            if new[0] >= SAME or good(new, old) and vmaf(to, site / 'clean' / w) >= was: return V, dict(crf=crf, weak=weak, psnr=[round(old[0], 2), round(new[0], 2)], ssim=[round(old[1], 4), round(new[1], 4)])
    raise RuntimeError('cannot be marked without losing quality')
def picture(site, w, k, to):
    I = np.asarray(Image.open(site / 'clean' / w).convert('RGB')); y = I.astype(np.float32) @ LUMA; H, W = y.shape; near = lambda g: (psnr(g @ LUMA, y), ssim(g @ LUMA, y), psnr(g, I)); old = near(np.asarray(Image.open(site / w).convert('RGB')).astype(np.float32))
    if old[0] < 24: raise RuntimeError('the uncompressed twin is of something else')
    d = next(seal(1, lambda q: I, (H, W))); P = pattern(k, w, W, H) * loud(y, 12); fine = np.random.default_rng(0).random((H, W), np.float32); e = Image.Exif(); e[0x8298] = SAY
    for weak in (1, .5):
        X = Image.fromarray(np.floor(I + (weak * (SEAL * d + SECRET['img'] * P) + fine)[..., None]).clip(0, 255).astype(np.uint8))
        for q in TRY['img']:
            b = io.BytesIO(); X.save(b, 'WEBP', quality=q, method=6, exif=e); g = np.asarray(Image.open(b).convert('RGB')); new = near(g.astype(np.float32))
            if good(new, old): to.write_bytes(b.getvalue()); return g[None], dict(q=q, weak=weak, psnr=[round(old[0], 2), round(new[0], 2)], ssim=[round(old[1], 4), round(new[1], 4)])
    raise RuntimeError('cannot be marked without losing quality')
def bits(rgb):
    """how many of Pixel Seal's 256 agree over all these pictures together, and log10 of the odds of that by chance"""
    import torch, pixelseal
    with torch.inference_mode(), ONE: p = torch.stack([network().detect(torch.from_numpy(x.astype(np.float32) / 255).permute(2, 0, 1)[None], is_video=False)['preds'][0, 1:] for x in rgb]).mean(0).numpy()
    same = int(((p > 0) == (pixelseal.BITS > .5)).sum()); return same, math.log10(sum(math.comb(256, j) for j in range(same, 257))) - 256 * math.log10(2)
def secret(left, k, w):
    """standard deviations from chance of the site pattern in what is left when the original is taken away"""
    H, W = left.shape; P = pattern(k, w, W, H); s = 6 * max(W, H) / EDGE[kind(w)]; m = left - cv2.GaussianBlur(left, (0, 0), 1.5 * s); m = cv2.GaussianBlur(m, (0, 0), .36 * s)
    return float((m * P).sum() / math.sqrt(float((m * m).sum() * (P * P).sum()) + 1e-9) * math.sqrt(P.size) / s)
def one(site, w, k):
    to = site / 'marked' / w; to.parent.mkdir(parents=True, exist_ok=True); part = to.with_name(to.name + '.part'); was = stamp(site / w)
    V, said = (clip if kind(w) == 'clips' else picture)(site, w, k, part)
    if kind(w) == 'clips': H = V.shape[1] * 2 // 3; some = V[::max(1, len(V) // 12)]; left = (V[:, :H].astype(np.float32).mean(0) - watch(site / 'clean' / w)[0][:, :H].astype(np.float32).mean(0)); rgb = [cv2.cvtColor(x, cv2.COLOR_YUV2RGB_I420) for x in some]
    else: left = V[0] @ LUMA - np.asarray(Image.open(site / 'clean' / w).convert('RGB')) @ LUMA; rgb = V
    said.update(bits=bits(rgb)[0], site=round(secret(left.astype(np.float32), k, w), 1), kb=[was[1] >> 10, part.stat().st_size >> 10])
    if said['site'] < 6: raise RuntimeError(f'the mark cannot be read back: {said}')
    os.replace(part, to); return dict(of=was, v=VERSION, twin=hashlib.sha256((site / 'clean' / w).read_bytes()).hexdigest(), **said)          # upload.py makes the proof of a date from these
def marked(site):
    """what has been marked, leaving out whatever was cut again since"""
    f = site / 'marked' / 'state.json'; S = json.loads(f.read_text()) if f.exists() else {}
    return {w: s for w, s in S.items() if s['v'] == VERSION and (site / w).exists() and s['of'] == stamp(site / w)}
def wanted(site):
    """what upload.py would upload, or everything there is where no data.js says"""
    import medialist
    return medialist.wanted(medialist.read(site / 'data.js')) if (site / 'data.js').exists() else sorted(f.relative_to(site / 'clean').as_posix() for k in ('img', 'clips') for f in (site / 'clean' / k).rglob('*.*') if f.suffix in ('.webp', '.mp4') and '.new.' not in f.name)
def mark(site, workers=4, part=''):
    import torch, keep
    torch.set_num_threads(1); cv2.setNumThreads(1); torch.cuda.is_available = lambda: False          # CS2 may be filming. One thread a file: on a busy PC several threads mostly wait for each other
    k = key(); S = marked(site); L = [w for w in wanted(site) if w not in S and part in w]; ready = [w for w in L if keep.fresh(site / w)]; bad = []; t = time.time(); f = site / 'marked' / 'state.json'; f.parent.mkdir(exist_ok=True)
    print(f'marked before {len(S)}, to mark {len(ready)}, no uncompressed twin {len(L) - len(ready)}', flush=True)
    def safe(w):
        for again in (1, 0):
            try: return w, one(site, w, k), None
            except Exception as x:
                if not again or isinstance(x, RuntimeError) and 'VMAF' not in str(x): return w, None, f'{type(x).__name__}: {x}'
                time.sleep(5)
    def save(): g = f.with_suffix('.part'); g.write_text(json.dumps(S)); os.replace(g, f)
    with ThreadPoolExecutor(workers) as ex:
        for n, (w, said, x) in enumerate(ex.map(safe, ready), 1):
            if x: bad.append(w); print('FAILED', w, x, flush=True)
            else: S[w] = said
            if n % 10 == 0 or n == len(ready): save()          # a job that is ended loses next to nothing
            if n % 100 == 0 or n == len(ready): print(f'{n} of {len(ready)}, {time.time() - t:.0f}s, failed {len(bad)}', flush=True)
    return not bad and len(ready) == len(L)
def check(site, files):
    import trace
    k = key(); names, T = index(site)
    for f in files:
        try: V = [np.asarray(Image.open(f).convert('RGB'))]
        except OSError: Z = watch(f)[0]; V = [cv2.cvtColor(x, cv2.COLOR_YUV2RGB_I420) for x in Z[::max(1, len(Z) // 12)]]
        b, odds = bits(V); print(f'\n{f}, {V[0].shape[1]}x{V[0].shape[0]}\n  Pixel Seal: {b} of 256 bits agree' + (f', by chance once in 10^{-odds:.0f}: it carries the mark' if odds < -6 else ': no sign of it'))
        votes = {}
        for x in V:
            c = T @ tiny(x); far = {}
            for j in np.argsort(-c)[:60]: far.setdefault(names[j][0], (float(c[j]), names[j][1]))
            for w, (s, at) in list(far.items())[:8]: votes.setdefault(w, []).append((s, at, x))
        best = (0, None)
        for w, L in sorted(votes.items(), key=lambda q: -sum(s for s, _, _ in q[1]))[:8]:
            z = []; C = watch(site / 'clean' / w)[0] if kind(w) == 'clips' else None
            for s, at, x in L:
                o = cv2.cvtColor(C[at], cv2.COLOR_YUV2RGB_I420) if C is not None else np.asarray(Image.open(site / 'clean' / w).convert('RGB')); e = trace.EDGE = EDGE[kind(w)]; o = cv2.resize(o, (e, round(o.shape[0] * e / o.shape[1])), interpolation=cv2.INTER_AREA); r = trace.read(x, o, name(w), k)
                if r: z.append(r.site)
            if z and sum(z) / math.sqrt(len(z)) > best[0]: best = (sum(z) / math.sqrt(len(z)), w)
        print(f'  site pattern: {best[1]}, {best[0]:.1f} standard deviations from chance' + (': it was copied from this site' if best[0] > 6 else ', which says nothing') if best[1] else '  nothing on this site looks like it')
def tiny(rgb): g = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (32, 18), interpolation=cv2.INTER_AREA).astype(np.float32).ravel(); g -= g.mean(); return g / (np.linalg.norm(g) + 1e-6)
def index(site):
    """a thumbnail of every marked picture, and of every tenth in a clip, to find what a copy is of"""
    f = site / 'marked' / 'index.npz'; S = marked(site); had = {}
    if f.exists(): q = np.load(f); had = {(a, int(b)): t for a, b, t in zip(q['w'], q['at'], q['t'])} if str(q['of']) == str(len(S)) else {}
    if not had:
        def look(w):
            if kind(w) != 'clips': return [((w, 0), tiny(np.asarray(Image.open(site / 'marked' / w).convert('RGB'))))]
            return [((w, j), tiny(cv2.cvtColor(x, cv2.COLOR_YUV2RGB_I420))) for j, x in enumerate(watch(site / 'marked' / w)[0]) if j % 10 == 0]
        with ThreadPoolExecutor(6) as ex: had = dict(q for L in ex.map(look, S) for q in L)
        np.savez(f, w=[a for a, _ in had], at=[b for _, b in had], t=np.stack(list(had.values())), of=str(len(S)))
    return list(had), np.stack(list(had.values()))
if __name__ == '__main__':
    what, site, *more = sys.argv[1:]; site = pathlib.Path(site); sys.stdout.reconfigure(encoding='utf8')
    if what == 'mark': sys.exit(0 if mark(site, int(more[0]) if more else 4, more[1] if len(more) > 1 else '') else 1)
    elif what == 'check': check(site, more)
    else: sys.exit(__doc__)
