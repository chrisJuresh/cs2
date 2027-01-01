"""Tie a film of evenly spaced stills to its log without slipping by one: the first spot of each side is the first cut after the player has stood still at spawn.
Both sides must give the same answer. Usage (from F:/cs2-data): python code/anchor.py <tag>...   -> data/capture/<tag>_t0.json (old value printed)"""
import json,subprocess,sys,os
import numpy as np
def cuts(tag,ss,n):
    raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','2','-ss',f'{max(0,ss):.3f}','-t',f'{n:.3f}','-i',f'data/capture/{tag}.mkv','-vf','scale=96:54:flags=area,fps=60,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    F=np.frombuffer(raw,np.uint8).reshape(-1,54,96).astype(np.int16); d=np.r_[0,np.abs(np.diff(F,axis=0)).mean((1,2))]; prev=np.r_[0,d[:-1]]
    return [(max(0,ss)+i/60,d[i]) for i in np.nonzero(d>np.maximum(5,3*prev))[0]]
def anchor(tag,verbose=True):
    log=json.load(open(f'data/capture/{tag}_log.json')); S=[e['id'].split('-')[1] for e in log]; starts=[n for n in range(len(log)) if n==0 or S[n]!=S[n-1]]; old=f'data/capture/{tag}_t0.json'; t0=json.load(open(old)) if os.path.exists(old) else None; base=log[0]['cuts'][0]; sides=[]
    for n in starts:
        L=[e['cuts'][0] for e in log[n:n+14] if e['id'].split('-')[1]==S[n]]; a=L[0]; w=(max(0,a-base-4),24) if n else (0,18); C=[t for t,_ in cuts(tag,*w)]; cand=[]
        for t in C+([C[0]-x for x in(.52,.78)] if C else []):          # the first cut itself can be too soft to see
            hit=np.mean([any(abs((t+x-a)-c)<.05 for c in C) for x in L]); quiet=not any(t-.95<c<t-.05 for c in C); cand.append((a-t,hit+.5*quiet,hit,quiet))
        sides.append(cand)
    best=[]
    for x in sides[0]:          # the answer both sides support best
        near=[max((y for y in o if abs(y[0]-x[0])<.06),key=lambda y:y[1],default=None) for o in sides[1:]]
        if all(near): best.append((sum(y[1] for y in [x]+near),[x]+near))
    best.sort(key=lambda b:-b[0]); top=best[0]; t=float(np.median([y[0] for y in top[1]])); rival=next((b for b in best if abs(b[1][0][0]-t)>.2),None); margin=top[0]-(rival[0] if rival else 0)
    print(tag,'score %.2f, next best %.2f |'%(top[0],rival[0] if rival else 0),' '.join('%.0f%%%s'%(y[2]*100,' still' if y[3] else ' MOVING') for y in top[1]),'| first cut %.2f s | moved by %s s'%(base-t,'new' if t0 is None else round(t-t0,2)),'' if margin>.3 and len(top[1])==len(starts) else 'CHECK',flush=True)
    return t,margin
def byclock(tag):
    """For films with few spots, where spacing can't tell neighbours apart: the file's last write is the end of the film, on the same clock as the log (within .05 to .4 s on 20 films matched above).
    Then settle on the hard cuts. Returns the offset and the share of spots with a cut right there."""
    v=f'data/capture/{tag}.mkv'; log=json.load(open(f'data/capture/{tag}_log.json')); d=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',v],capture_output=True,text=True).stdout)
    t=os.stat(v).st_mtime-d-.08; C=[x for x,_ in cuts(tag,0,d)]; L=[e['cuts'][0] for e in log]; off=[c-(a-t) for a in L for c in C if abs(c-(a-t))<.4]
    best=max(off,key=lambda o:(sum(any(abs(c-(a-t)-o)<.05 for c in C) for a in L),-abs(o)),default=0); hit=float(np.mean([any(abs(c-(a-t)-best)<.05 for c in C) for a in L]))
    print(tag,'by the clock, settled by %+.2f s, cuts seen at %.0f%% of %d spots'%(best,hit*100,len(L)),flush=True); return t-best,hit
def ends(tag):
    """For films whose smokes drift across the picture: the file's clock, checked against the hard cuts in the first and last 70 seconds. Returns the offset and how many spots have a cut right there, at the worse end."""
    v=f'data/capture/{tag}.mkv'; log=json.load(open(f'data/capture/{tag}_log.json')); d=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',v],capture_output=True,text=True).stdout); t=os.stat(v).st_mtime-d-.08; W=[]
    for a,b in((0,min(70,d)),(max(0,d-70),d)): W.append(([x for x,_ in cuts(tag,a,b-a)],[e['cuts'][0]-t for e in log if a+.5<e['cuts'][0]-t<b-.3]))
    hit=lambda o:min(float(np.mean([any(abs(c-x-o)<.05 for c in C) for x in L])) if L else 1. for C,L in W)
    o=max(np.arange(-.45,.46,.03),key=lambda o:(round(hit(o),3),-abs(o))); print(tag,'by the clock, settled by %+.2f s, cuts seen at %.0f%% of spots at the worse end'%(o,hit(o)*100),flush=True); return t-float(o),hit(o)
if __name__=='__main__':
    for t in sys.argv[1:]:
        t0,m=anchor(t)
        if m>.3 and not os.environ.get('DRY'): json.dump(t0,open(f'data/capture/{t}_t0.json','w'))
