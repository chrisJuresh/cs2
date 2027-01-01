"""Spots pros hold that the numbered positions miss, because those only count where the first enemy comes into view. Full buys.
Usage (from F:/cs2-data): python code/holds.py [maps]  ->  data/holds/<map>.json, after tracks.py, buys.py and links.py; names go in data/holdnames/<map>.json; bybuy.py puts it on the site data.
A hold: a living player stays within 120 units for three seconds, so running through a place doesn't count. Shares are of the rounds that got that far.
CT, early: 8 to 40 seconds into the round. CT, late: from 40 seconds until the bomb is planted or the round is decided. Close to a numbered position it is that position, not a new spot.
T, after the plant: from three seconds after it, per bomb site, while a CT is alive. The tracks stop 115 seconds into the round, so only plants with at least 12 seconds left on them count."""
import sys; sys.path.insert(0,'code')
from links import *
from scipy.spatial import cKDTree
STILL,LONG,R_,APART=120,6,250,380       # units and half seconds of a hold; size of a spot; closest two spots, or a spot and a numbered position
MIN=dict(early=.2,late=.13,plant=.2); MOST=dict(early=4,late=5,plant=4); LEAST_=8
def holds(P,ok):     # rounds x half seconds x 5: the player stays here for the next three seconds, and may count all that time
    d=np.stack([np.linalg.norm(P[:,k:P.shape[1]-LONG+k,:,:2]-P[:,:-LONG,:,:2],axis=-1) for k in(2,4,6)]).max(0); h=(d<STILL)&(np.abs(P[:,LONG:,:,2]-P[:,:-LONG,:,2])<60); return h&np.stack([ok[:,k:ok.shape[1]-LONG+k] for k in(0,3,6)]).all(0)
def spots(P,h,total,low,most,taken):     # the places held in the most rounds, one after the other
    r,f,p=np.nonzero(h); X=P[r,f,p,:3]*W; out=[]; taken=[np.array(t)*W for t in taken]
    if taken: free=np.stack([np.linalg.norm(X-t,axis=1) for t in taken]).min(0)>APART-R_/2; X,r,f=X[free],r[free],f[free]
    while len(out)<most and len(X):
        c=np.round(X/120).astype(int); u,i=np.unique(c,axis=0,return_inverse=True); i=i.ravel(); n=np.bincount(np.unique(np.c_[i,r],axis=0)[:,0],minlength=len(u)); best=None
        for b in np.argsort(-n)[:8]:
            m=np.median(X[i==b],axis=0)
            for _ in range(4): z=np.linalg.norm(X-m,axis=1)<=R_; m=X[z].mean(0)
            s=len(np.unique(r[z])); best=(s,m,z) if best is None or s>best[0] else best
        s,m,z=best
        if s<max(low*total,LEAST_): break
        c=np.round(X[z]/40).astype(int); u,i,n=np.unique(c,axis=0,return_inverse=True,return_counts=True); q=X[z][i.ravel()==n.argmax()]; q=q[np.linalg.norm(q-np.median(q,axis=0),axis=1).argmin()]      # where they stand most, a place someone really stood
        far=all(np.linalg.norm(q-t)>APART for t in taken)
        if far: out.append(dict(at=q/W,rounds=np.unique(r[z]),t=float(np.median(f[z])))); taken.append(q)
        keep=np.linalg.norm(X-q,axis=1)>(APART-R_/2 if far else R_/2); X,r,f=X[keep],r[keep],f[keep]
    return out
def trim(o):     # later spots are held clearly more often later than early; too few plants say nothing
    late=[h for h in o['ct'] if h['when']=='late' and h['late']>=MIN['late'] and h['late']>1.15*h['early']]; return dict(ct=[h for h in o['ct'] if h['when']=='early']+sorted(late,key=lambda h:-h['late'])[:4],t=[h for h in o['t'] if h['plants']>=25])
if __name__=='__main__':
    ERA['de_overpass']=(45,57); S=json.load(open('data/buys.json')); O=json.load(open('data/positions2.json')); os.makedirs('data/holds',exist_ok=True); A=rounds(); PL=pl.scan_parquet(C+'positions.parquet')
    over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}
    E=pl.read_parquet(C+'events.parquet'); plant={(u,r):(t,s) for u,r,t,s in E.filter(pl.col('type')=='plant').select('map_uid','real_round','time','site').iter_rows()}; end={(u,r):t for u,r,t in E.filter(pl.col('type')=='end').select('map_uid','real_round','time').iter_rows()}
    for m in sys.argv[1:] or sorted(S):
        meta=json.load(open(f'data/contact/{m}.json')); B,dec=load(m,meta,over); K=[(a['map_uid'],a['real_round']) for a in meta]; n=len(K); hs=np.arange(N); listed=[[p[q] for q in 'xyz'] for c in S[m]['ct']['buys']['full']['pos'] for p in O[f'{m}|ct']['pos']+S[m]['ct']['extra'] if p['c']==c['c']]
        q=PL.filter((pl.col('map_name')==m)&pl.col('alive')).select('X','Y','Z','place').head(400000).collect(); tree=cKDTree(q.select('X','Y','Z').to_numpy()*W); pn=q['place'].to_list(); place=lambda x:pn[tree.query(x*W)[1]]
        win=np.array([a['win'] for a in meta]); D=B[:,:,:5]; up=D[...,3]>0; und=hs[None]<dec[:,None]
        e=holds(D,up&(und&(hs>=16)&(hs<80))[:,:,None]); l=holds(D,up&(und&(hs>=80))[:,:,None]); far=dec>=92      # rounds still open at 46 seconds
        out=dict(ct=[],t=[]); first=spots(D,e,n,MIN['early'],MOST['early'],listed); later=spots(D,l,int(far.sum()),MIN['late'],MOST['late'],listed+[s['at'] for s in first])
        def share(h,at,ok): r,f,p=np.nonzero(h); z=np.linalg.norm((D[r,f,p,:3]-at)*W,axis=1)<=R_; return len(np.intersect1d(np.unique(r[z]),np.flatnonzero(ok)))/max(1,ok.sum())
        for k,s in [('early',s) for s in first]+[('late',s) for s in later]:
            out['ct'].append(dict(when=k,x=float(s['at'][0]),y=float(s['at'][1]),z=float(s['at'][2]),place=place(s['at']),early=share(e,s['at'],np.ones(n,bool)),late=share(l,s['at'],far),n=len(s['rounds'])))
        T=B[:,:,5:]; ct=(up.sum(2)>0)
        for site in 'AB':
            on_=np.array([plant.get(k,(999,''))[1]==site and plant[k][0]<=103 for k in K]); pt=np.array([plant.get(k,(999,''))[0] for k in K])*2; et=np.array([end.get(k,999) for k in K])*2
            ok=(T[...,3]>0)&(ct&(hs>=pt[:,None]+6)&(hs<et[:,None]))[:,:,None]&on_[:,None,None]; h=holds(T,ok)
            for s in spots(T,h,int(on_.sum()),MIN['plant'],MOST['plant'],[]): r=s['rounds']; out['t'].append(dict(when=site,x=float(s['at'][0]),y=float(s['at'][1]),z=float(s['at'][2]),place=place(s['at']),share=len(r)/int(on_.sum()),n=len(r),win=float((win[r]=='t').mean()),base=float((win[on_]=='t').mean()),plants=int(on_.sum())))
        out=trim(out)
        out['rounds']=n; out['later']=int(far.sum()); json.dump(out,open(f'data/holds/{m}.json','w')); print('##',m,n,'rounds,',int(far.sum()),'still open at 46 s',flush=True)
        for s in out['ct']: print(f"   CT {s['when']:5s} {s['place']:16s} early {s['early']:.2f} late {s['late']:.2f}  ({s['x']:.0f}, {s['y']:.0f}, {s['z']:.0f})")
        for s in out['t']: print(f"   T after {s['when']} {s['place']:16s} {s['share']:.2f} of {s['plants']} plants, won {s['win']:.2f} (all {s['base']:.2f})  ({s['x']:.0f}, {s['y']:.0f}, {s['z']:.0f})")
