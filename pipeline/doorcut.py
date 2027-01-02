"""Put the door's opening shot in front of the clip, with what to do written on it, and keep a small label on the rest.
Usage (from F:/cs2-data): python code/doorcut.py <tag> <site> [ids,comma]. Keeps the plain clip in data/capture/plainclips, and starts from it every time, so it can be run again. Run it after recut.py."""
import sys; sys.path.insert(0,'code')
import json,os,shutil,subprocess,sync,cut,hashlib,keep as twin
TEXT=dict(open=('Open this door first','Door open'),away=('Open this door first, away from you','Door open, swung away'),toward=('Open this door first, toward you','Door open, swung toward you'),shut=('Keep this door closed','Door closed'))
GLASS=dict(open=('Break this glass first','Glass broken'),shut=('Leave this glass whole','Glass whole'))
FONT="drawtext=fontfile='C\\:/Windows/Fonts/seguisb.ttf':text='{}':x=24:y={}:fontsize={}:fontcolor=white:box=1:boxcolor=0x14110f@0.72:boxborderw={}"
def away(src,t0,e):
    """the moment the camera stepped through the door to push it: first and last second of pictures unlike the view before. The picture comes a little after the command, never by the same amount"""
    import numpy as np
    a=e['go']-.3; W,H=64,36; raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',f'{a-t0:.3f}','-t','1.0','-i',src,'-vf',f'fps=60,scale={W}:{H},format=gray','-f','rawvideo','-'],capture_output=True).stdout
    F=np.frombuffer(raw,np.uint8).reshape(-1,H,W).astype(float); d=np.median(np.abs(F-F[0]),axis=(1,2)); bad=np.flatnonzero(d>6)          # the door is a small part of the picture, so the middle difference only moves when the whole view does
    assert len(bad) and bad[-1]-bad[0]<35,(e['id'],d.round(1).tolist()); return [a+(bad[0]-1.5)/60,a+(bad[-1]+2)/60]
def one(e,src,t0,site):
    i=e['id']; m=i.split('-')[0]; f=f'{site}/clips/{m}/{i}.mp4'; keep=f'data/capture/plainclips/{i}.mp4'; mark=keep+'.json'; os.makedirs('data/capture/plainclips',exist_ok=True); md=lambda p:hashlib.md5(open(p,'rb').read()).hexdigest()
    if not os.path.exists(f): return i,'no clip'
    if not(os.path.exists(mark) and json.load(open(mark))==md(f)): shutil.copy2(f,keep); best=twin.clean(f); shutil.copy2(best,keep+'.clean.mp4') if os.path.exists(best) else os.path.exists(keep+'.clean.mp4') and os.remove(keep+'.clean.mp4')          # a clip this script did not make is a fresh, plain one
    plain=keep+'.clean.mp4' if os.path.exists(keep+'.clean.mp4') else keep          # from the uncompressed one where there is one: compressed once, not twice
    say,tag=(GLASS if e.get('glass') else TEXT)[e['need'] if not e.get('glass') or e['need'] in GLASS else 'open']; a,b=e['cuts'][0]+.25,e['go']+1.45
    sk=away(src,t0,e) if e.get('skip') else None; b+=sk[1]-sk[0] if sk else 0; P=[(a,sk[0]),(sk[1],b)] if sk else [(a,b)]; pre=''.join(f"[0:v]trim={x-a:.3f}:{y-a:.3f},setpts=PTS-STARTPTS,{cut.pace(src,(x,y),t0)}scale=854:480:flags=lanczos,setsar=1[q{k}];" for k,(x,y) in enumerate(P))+''.join(f'[q{k}]' for k in range(len(P)))+f'concat=n={len(P)}:v=1,'
    g=pre+f"{FONT.format(say,'h-56',28,11)}[a];[1:v]fps=30,setsar=1,{FONT.format(tag,'h-44',19,8)}[b];[a][b]concat=n=2:v=1,format=yuv420p[v]"
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',f'{a-t0:.3f}','-t',f'{b-a+.1:.3f}','-i',src,'-i',plain,'-filter_complex',g,'-map','[v]','-an','-fps_mode','vfr',*twin.raw(f)],capture_output=True,text=True)
    if r.returncode: return i,r.stderr[:300]
    x=twin.clip(f,cut.ENC)
    if x: return i,x[:300]
    json.dump(md(f),open(mark,'w')); return i,'ok'
if __name__=='__main__':
    tag,site=sys.argv[1:3]; ids=sys.argv[3].split(',') if len(sys.argv)>3 else None; t0=sync.cached(tag)
    for e in json.load(open(f'data/capture/{tag}_log.json')):
        if not ids or e['id'] in ids: print(*one(e,f'data/capture/{tag}.mkv',t0,site),flush=True)
