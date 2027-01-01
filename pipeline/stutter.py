"""Find takes whose picture froze or skipped: frames that repeat while the view is moving.
Usage (from F:/cs2-data): python code/stutter.py <tag> [every nth take]   -> data/capture/<tag>_stutter.json {take index: [moving frames, repeated, longest freeze ms, biggest skip]}"""
import sys; sys.path.insert(0,'code')
import json, subprocess, numpy as np, sync
from concurrent.futures import ThreadPoolExecutor
W,H,FPS=320,180,60
def look(src,ss,n):
    raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',f'{max(0,ss):.3f}','-i',src,'-t',f'{n:.3f}','-vf',f'scale={W}:{H}:flags=area,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    F=np.frombuffer(raw,np.uint8)[:len(raw)//(W*H)*W*H].reshape(-1,H,W).astype(np.int16)
    return np.abs(np.diff(F,axis=0)).mean((1,2)) if len(F)>1 else np.zeros(0)
def judge(d):
    mov=rep=run=long=0; skip=0
    for i,x in enumerate(d):
        a,b=d[max(0,i-5):i],d[i+1:i+6]; m=min(np.median(a),np.median(b)) if len(a) and len(b) else 0      # moving both before and after, so a view that comes to rest doesn't count
        if m<.8: run=0; continue
        mov+=1
        if x<.2*m: rep+=1; run+=1; long=max(long,run)
        else: run=0
    return [mov,rep,round(long*1000/FPS)]
def take(a):
    k,e,src,t0=a
    s=(e.get('run',e['rel'])-.6 if e.get('start') else e['rel']-.9); s=max([s]+[c+.08 for c in e['cuts'] if s<c<e['rel']]); z=min(e['rel']+.8,(e.get('cam') or e.get('off') or e['end'])-.05)
    return k,judge(look(src,s-t0,z-s))
if __name__=='__main__':
    tag=sys.argv[1]; n=int(sys.argv[2]) if len(sys.argv)>2 else 1; log=json.load(open(f'data/capture/{tag}_log.json')); src=f'data/capture/{tag}.mkv'; t0=sync.cached(tag)
    with ThreadPoolExecutor(4) as ex: R=dict(ex.map(take,[(k,e,src,t0) for k,e in enumerate(log) if k%n==0 and 'rel' in e and 'end' in e]))
    if n==1: json.dump(R,open(f'data/capture/{tag}_stutter.json','w'))
    M=[r for r in R.values() if r[0]>=10]; sh=[r[1]/r[0] for r in M]; L=[r[2] for r in M]
    print(tag,'takes',len(R),'moving',len(M),'repeated frames: median %.1f%% p90 %.1f%% max %.0f%%'%tuple(100*np.percentile(sh,[50,90,100])),'longest freeze ms: median %d p90 %d max %d'%tuple(np.percentile(L,[50,90,100])),'takes with a freeze of 50 ms or more',sum(x>=50 for x in L))
