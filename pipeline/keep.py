"""Keep every picture and clip as it was before compression too, in <site>/clean/, for fingerprint.py to put the hidden marks in.
Whatever writes <site>/img/... or <site>/clips/... does it through here. The compressed one comes out exactly as it did before."""
import os, subprocess
RAW = ['-c:v', 'libx264', '-qp', '0', '-preset', 'veryfast', '-threads', '2', '-movflags', '+faststart']          # lossless
FF = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y']
def clean(f):
    """where the uncompressed twin of a site file is"""
    p = str(f).replace('\\', '/').split('/'); k = max(i for i, x in enumerate(p) if x in ('img', 'clips')); q = '/'.join([*p[:k], 'clean', *p[k:]])
    os.makedirs(os.path.dirname(q), exist_ok=True); return q
def fresh(f):
    """is there a twin, and is it of this very file? Cutting writes both within moments; a file much newer than its twin was cut by something that does not keep one"""
    q = clean(f); return os.path.exists(q) and os.path.getmtime(q) > os.path.getmtime(f) - 60
def picture(img, f, quality):
    for to, how in ((clean(f), dict(lossless=True, quality=0, method=0)), (f, dict(quality=quality, method=6))): img.save(to + '.tmp', 'WEBP', **how); os.replace(to + '.tmp', to)
def raw(f):
    """the end of an ffmpeg command: write the clip lossless. Call clip() after it"""
    return [*RAW, clean(f) + '.new.mp4']
def both(graph, f, enc):
    """-filter_complex and the rest of an ffmpeg command: the graph's [v] goes lossless and compressed in the same run. Call done() after it.
    Clips whose parts run at different rates need this: compressed in a second run their times or their sizes come out a little different"""
    how = ['-an', '-fps_mode', 'vfr']; return ['-filter_complex', graph + ';[v]split[kept][sent]', '-map', '[kept]', *how, *raw(f), '-map', '[sent]', *how, *enc, '-movflags', '+faststart', f + '.new.mp4']
def done(r, f):
    """put both in their places once that ffmpeg (r) has ended. Returns what went wrong, empty if nothing did"""
    if r.returncode: return (r.stderr or '').strip() or f'ffmpeg ended early, code {r.returncode}'          # stopped from outside: it says nothing itself
    os.replace(f + '.new.mp4', f); os.replace(clean(f) + '.new.mp4', clean(f)); return ''
def clip(f, enc):
    """compress what raw() wrote, for clips with one rate throughout. Returns what went wrong, empty if nothing did"""
    return done(subprocess.run([*FF, '-i', clean(f) + '.new.mp4', '-map', '0:v', '-an', '-fps_mode', 'vfr', '-enc_time_base', 'demux', *enc, '-movflags', '+faststart', f + '.new.mp4'], capture_output=True, text=True), f)
