"""For short recordings sync.py can't place: score every offset with all logged jumps (not just each take's first), and show the best few. Usage (from F:/cs2-data): python code/synctop.py <tag>..."""
import sys,json,numpy as np; sys.path.insert(0,'code'); from sync import frames; from clockproof import clock
for tag in sys.argv[1:]:
    L=json.load(open(f'data/capture/{tag}_log.json')); A=np.array(sorted({c for e in L for c in e.get('cuts',[])})); c0=clock(tag); d=[0]; last=None; ss=0
    while ss<480:
        F=frames(f'data/capture/{tag}.mkv',ss=ss,n=60).astype(np.int16)
        if not len(F): break
        if last is not None: d.append(np.abs(F[0]-last).mean())
        d+=list(np.abs(np.diff(F,axis=0)).mean((1,2))); last=F[-1]; ss+=60
    d=np.array(d); m=np.array([np.median(d[max(0,i-6):i+7]) for i in range(len(d))]); c=np.clip(d/(m+.6),0,12); c=np.where(c>2.5,c,0); c=np.maximum(c,np.maximum(np.r_[0,c[:-1]],np.r_[c[1:],0])*.5); R=[]
    for o in np.arange(-1.5,1.5,1/60):
        i=np.round((A-c0+o)*60).astype(int); i=i[(i>=0)&(i<len(c))]; R.append((c[i].mean(),o,(c[i]>0).mean()))
    top=[]
    for r in sorted(R,reverse=True):
        if all(abs(r[1]-t[1])>.07 for t in top): top.append(r)
        if len(top)==4: break
    print(tag,len(L),'takes',len(A),'jumps',len(d)//60,'s |',' | '.join(f'{o:+.2f}s score {s:.1f} seen {h:.0%}' for s,o,h in top),flush=True)
