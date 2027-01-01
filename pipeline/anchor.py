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
if __name__=='__main__':
    for t in sys.argv[1:]:
        t0,m=anchor(t)
        if m>.3 and not os.environ.get('DRY'): json.dump(t0,open(f'data/capture/{t}_t0.json','w'))
