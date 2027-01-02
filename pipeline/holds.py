"""Spots pros hold that the numbered positions miss, because those only count where the first enemy comes into view.
Usage (from F:/cs2-data): python code/holds.py [maps]  ->  data/holds/<map>.json, after tracks.py, buys.py and links.py; names go in data/holdnames/<map>.json; bybuy.py puts it on the site data.
A dot is where living players stand within 120 units for three seconds. How often a dot or a position is used also counts who moves around inside it for three seconds, never
more than 250 units from where they started: standing only would count spots with room to move too low. Walking or running across is further than that, and being near it for a moment is not enough. Shares are of the rounds that got that far.
CT, early: 8 to 40 seconds into the round. CT, late: from 40 seconds until the bomb is planted or the round is decided. Close to a numbered position it is that position, not a new spot.
T, wait: from 8 seconds until the plant, away from the numbered positions. Half buys, ecos and pistol rounds get their own dots where there are enough rounds.
T, after the plant: from three seconds after it, per bomb site, while a CT is alive. The tracks stop 115 seconds into the round, so only plants with at least 12 seconds left on them count.
"used": the same share for every numbered position, so that the site can show both side by side: CT 8 to 40 seconds into the round, T from 8 seconds until the plant.
A hold counts for the nearest numbered position only: some are closer together than the size of a spot, and both would count the same player.
Every dot also gets the numbers a numbered position has (holdstats.py), from the very rounds and players its share counts."""
import sys; sys.path.insert(0,'code')
from links import *
import holdstats
from scipy.spatial import cKDTree
STILL,ROOM,LONG,R_,APART=120,250,6,250,380       # units a player moves at most while standing, and while staying at a spot; half seconds of a hold; size of a spot; closest two spots, or a spot and a numbered position
ROUNDS=40; MIN=dict(early=.2,late=.13,plant=.2,wait=.2); ALL_=99; LEAST_=8      # the smallest share of rounds for a dot; no limit on how many
def holds(P,ok,room=STILL):     # rounds x half seconds x 5: the player stays here for the next three seconds, and may count all that time
    d=np.stack([np.linalg.norm(P[:,k:P.shape[1]-LONG+k,:,:2]-P[:,:-LONG,:,:2],axis=-1) for k in(2,4,6)]).max(0); h=(d<room)&(np.abs(P[:,LONG:,:,2]-P[:,:-LONG,:,2])<60); return h&np.stack([ok[:,k:ok.shape[1]-LONG+k] for k in(0,3,6)]).all(0)
def inside(D,h,hw,r,f,p,q):     # of these moments, the ones at spot q: standing there (h), or moving around (hw) without leaving it for three seconds
    far=lambda k:np.linalg.norm((D[r,f+k,p,:3]-q)*W,axis=1)<=R_
    return far(0)&(h[r,f,p]|np.stack([far(k) for k in range(1,LONG+1)]).all(0))
def spots(P,h,total,low,most,taken):     # the places held in the most rounds, one after the other
    r,f,p=np.nonzero(h); X=P[r,f,p,:3]*W; out=[]; taken=[np.array(t)*W for t in taken]
    if taken: free=np.stack([np.linalg.norm(X-t,axis=1) for t in taken]).min(0)>APART-R_/2; X,r,f,p=X[free],r[free],f[free],p[free]
    while len(out)<most and len(X):
        c=np.round(X/120).astype(int); u,i=np.unique(c,axis=0,return_inverse=True); i=i.ravel(); n=np.bincount(np.unique(np.c_[i,r],axis=0)[:,0],minlength=len(u)); best=None
        for b in np.argsort(-n)[:8]:
            m=np.median(X[i==b],axis=0)
            for _ in range(4): z=np.linalg.norm(X-m,axis=1)<=R_; m=X[z].mean(0)
            s=len(np.unique(r[z])); best=(s,m,z) if best is None or s>best[0] else best
        s,m,z=best
        if s<max(low*total,LEAST_): break
        Y=X[z]; free=np.stack([np.linalg.norm(Y-t,axis=1) for t in taken]).min(0)>APART if taken else np.ones(len(Y),bool); need=max(low*total,LEAST_); around=lambda q:len(np.unique(r[np.linalg.norm(X-q,axis=1)<=R_]))>=need
        def most_(Y): c=np.round(Y/40).astype(int); u,i,n=np.unique(c,axis=0,return_inverse=True,return_counts=True); q=Y[i.ravel()==n.argmax()]; return q[np.linalg.norm(q-np.median(q,axis=0),axis=1).argmin()]      # where they stand most, a place someone really stood
        q=most_(Y)
        if not free[np.linalg.norm(Y-q,axis=1).argmin()] and free.any() and around(p2:=most_(Y[free])): q=p2      # too close to another spot: the next best place in it that is not
        if not around(q): q=Y[np.linalg.norm(Y-m,axis=1).argmin()]      # that place alone is too rare: the middle of all of them
        far=all(np.linalg.norm(q-t)>APART for t in taken)
        if far: out.append(dict(at=q/W,rounds=np.unique(r[z]),t=float(np.median(f[z])),who=np.c_[r[z],p[z],f[z]])); taken.append(q)
        keep=np.linalg.norm(X-q,axis=1)>(APART-R_/2 if far else R_/2); X,r,f,p=X[keep],r[keep],f[keep],p[keep]
    return out
def stay(found,old,P,h,need):     # a dot that is still held often enough keeps its place when the search lands elsewhere in the same area, too close for both
    gap=lambda a,b:np.linalg.norm((np.array(a)-np.array(b))*W); r,f,p=np.nonzero(h); X=P[r,f,p,:3]; new=[s for s in found if all(gap(s['at'],q)>150 for q in old)]
    for q in old:
        if any(gap(s['at'],q)<=150 for s in found): continue
        z=np.linalg.norm((X-np.array(q))*W,axis=1)<=R_; n=np.unique(r[z]); s=min(new,key=lambda s:gap(s['at'],q),default=None)
        if s is not None and gap(s['at'],q)<=APART and len(n)>=need: s.update(at=np.array(q,float),rounds=n); new=[t for t in new if t is not s]
    return found
def same(o,was):     # a dot that is still there keeps its place, and so its name and picture
    left=list(was)
    for h in sorted(o,key=lambda h:min([np.linalg.norm([h[q]-p[q] for q in 'xyz']) for p in was if p['when']==h['when']],default=9e9)):
        q=min((p for p in left if p['when']==h['when']),key=lambda p:np.linalg.norm([h[q]-p[q] for q in 'xyz']),default=None)
        if q is not None and np.linalg.norm([h[k]-q[k] for k in 'xyz'])<=150: left.remove(q); h.update({k:q[k] for k in('x','y','z','place')}); h['kept']=True
    return o
def count(B,dec,K,win,sd,listed,plant,end,place,was=()):     # the dots of one side on one kind of buy
    n=len(K); hs=np.arange(N); up=B[:,:,:5,3]>0; und=hs[None]<dec[:,None]; out=[]; D=B[:,:,:5] if sd=='ct' else B[:,:,5:]; live=D[...,3]>0; far=dec>=92      # rounds still open at 46 seconds
    def who(h,hw,at,ok): r,f,p=np.nonzero(hw); z=ok[r]&(np.linalg.norm((D[r,f,p,:3]-at)*W,axis=1)<=R_); r,f,p=r[z],f[z],p[z]; z=inside(D,h,hw,r,f,p,at); return np.c_[r[z],p[z],f[z]]      # everyone who holds it: round, player, half second
    old=lambda w:[[p[q] for q in 'xyz'] for p in was if p['when']==w]; least=lambda w,t:max(MIN[w]*t,LEAST_)
    share=lambda h,hw,at,ok: len(np.unique(who(h,hw,at,ok)[:,0]))/max(1,ok.sum()); all_=np.ones(n,bool)
    xyz=lambda s:dict(x=float(s['at'][0]),y=float(s['at'][1]),z=float(s['at'][2]),place=place(s['at']))
    if sd=='ct':
        e=holds(D,live&(und&(hs>=16)&(hs<80))[:,:,None]); l=holds(D,live&(und&(hs>=80))[:,:,None]); ew=holds(D,live&(und&(hs>=16)&(hs<80))[:,:,None],ROOM); lw=holds(D,live&(und&(hs>=80))[:,:,None],ROOM); first=stay(spots(D,e,n,MIN['early'],ALL_,listed),old('early'),D,e,least('early',n)); later=stay(spots(D,l,int(far.sum()),MIN['late'],ALL_,listed+[s['at'] for s in first]),old('late'),D,l,least('late',int(far.sum())))
        for k,s in [('early',s) for s in first]+[('late',s) for s in later]:
            h=dict(when=k,**xyz(s),early=share(e,ew,s['at'],all_),late=share(l,lw,s['at'],far),n=len(s['rounds']),_who=who(e,ew,s['at'],all_) if k=='early' else who(l,lw,s['at'],far),_of=all_ if k=='early' else far)
            a,z=share(e,e,s['at'],all_),share(l,l,s['at'],far)
            if k=='early' or z>=MIN['late'] and z>1.15*a: out.append(h)      # later spots are held clearly more often later than early
        return out,int(far.sum())
    ok=live&(und&(hs>=16))[:,:,None]; h,hw=holds(D,ok),holds(D,ok,ROOM)      # where Ts wait before the plant
    for s in stay(spots(D,h,n,MIN['wait'],ALL_,listed),old('wait'),D,h,least('wait',n)):
        if place(s['at'])!='TSpawn': out.append(dict(when='wait',**xyz(s),share=share(h,hw,s['at'],all_),n=len(s['rounds']),_who=who(h,hw,s['at'],all_),_of=all_))
    ct=up.sum(2)>0; pt=np.array([plant.get(k,(999,''))[0] for k in K])*2; et=np.array([end.get(k,999) for k in K])*2
    for site in 'AB':
        on_=np.array([plant.get(k,(999,''))[1]==site and plant[k][0]<=103 for k in K],bool)
        if on_.sum()<25: continue      # too few plants say nothing
        ok=live&(ct&(hs>=pt[:,None]+6)&(hs<et[:,None]))[:,:,None]&on_[:,None,None]; h,hw=holds(D,ok),holds(D,ok,ROOM)
        for s in stay(spots(D,h,int(on_.sum()),MIN['plant'],ALL_,[]),old(site),D,h,least('plant',int(on_.sum()))): w=who(h,hw,s['at'],on_); r=np.unique(w[:,0]); out.append(dict(when=site,**xyz(s),share=len(r)/int(on_.sum()),n=len(r),win=float((win[r]=='t').mean()),base=float((win[on_]=='t').mean()),plants=int(on_.sum()),_who=w,_of=on_,_from=pt))
    return out,int(far.sum())
def used(B,dec,sd,at):     # {position: share of all rounds in which someone holds it}, counted as for an early dot
    hs=np.arange(N); D=B[:,:,:5] if sd=='ct' else B[:,:,5:]; ok=(D[...,3]>0)&((hs[None]<dec[:,None])&(hs>=16)&(hs<(80 if sd=='ct' else N)))[:,:,None]; h,hw=holds(D,ok),holds(D,ok,ROOM); r,f,p=np.nonzero(hw); X=D[r,f,p,:3]; out={}
    d=np.stack([np.linalg.norm((X-np.array(q))*W,axis=1) for q in at.values()],1); i=np.where(d.min(1)<=R_,d.argmin(1),-1) if len(X) else np.zeros(0,int)
    for k,(c,q) in enumerate(at.items()): z=i==k; a=(r[z],f[z],p[z]); out[c]=len(np.unique(a[0][inside(D,h,hw,*a,np.array(q))]))/len(B)
    return out
if __name__=='__main__':
    from buys import classes
    S=json.load(open('data/buys.json')); O=json.load(open('data/positions2.json')); os.makedirs('data/holds',exist_ok=True); A=rounds(); PL=pl.scan_parquet(C+'positions.parquet'); KB={(u,r,s):b for u,r,s,b in classes(A).select('map_uid','real_round','side','buy').iter_rows()}
    over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}
    E=pl.read_parquet(C+'events.parquet'); plant={(u,r):(t,s) for u,r,t,s in E.filter(pl.col('type')=='plant').select('map_uid','real_round','time','site').iter_rows()}; end={(u,r):t for u,r,t in E.filter(pl.col('type')=='end').select('map_uid','real_round','time').iter_rows()}
    for m in sys.argv[1:] or sorted(S):
        q=PL.filter((pl.col('map_name')==m)&pl.col('alive')).select('X','Y','Z','place').collect(); q=q.sample(min(400000,q.height),seed=1); tree=cKDTree(q.select('X','Y','Z').to_numpy()*W); pn=q['place'].to_list(); place=lambda x:pn[tree.query(x*W)[1]]
        was=json.load(open(f'data/before/holds/{m}.json')) if os.path.exists(f'data/before/holds/{m}.json') else dict(ct=[],t=[]); out=dict(buys={})
        for d,bs in(('contact',['full']),('contact_rest',['half','eco','pistol'])):
            meta=meta_(d,m); B,dec=load(m,meta,over); key=[(a['map_uid'],a['real_round']) for a in meta]; win=np.array([a['win'] for a in meta])
            for b,sd in itertools.product(bs,('ct','t')):
                keep=np.array([i for i,k in enumerate(key) if b=='full' or KB.get((*k,sd))==b],int); o=dict(rounds=len(keep),later=0,holds=[],used={}); at={p['c']:p.get('at') or [p[q] for q in 'xyz'] for c in S[m][sd]['buys'][b]['pos'] for p in O[f'{m}|{sd}']['pos']+S[m][sd]['extra'] if p['c']==c['c']}
                if at: o['used']=used(B[keep],dec[keep],sd,at)
                if len(keep)>=ROUNDS:
                    listed=[at for c in S[m][sd]['buys'][b]['pos'] for p in O[f'{m}|{sd}']['pos']+S[m][sd]['extra'] if p['c']==c['c'] for at in [[p[q] for q in 'xyz']]+([p['at']] if p.get('at') else [])]      # where its picture is taken, and the middle of the spot
                    o['holds'],o['later']=count(B[keep],dec[keep],[key[i] for i in keep],win[keep],sd,listed,plant,end,place,was.get(sd,[]) if b=='full' else was.get('buys',{}).get(b,{}).get(sd,{}).get('holds',[]))
                if b=='full': out[sd]=same(o['holds'],was[sd]); out.setdefault('used',{})[sd]=o['used']; out['rounds'],out['later']=o['rounds'],o['later']
                else: out['buys'].setdefault(b,{})[sd]=dict(o,holds=same(o['holds'],out[sd]+was.get('buys',{}).get(b,{}).get(sd,{}).get('holds',[])))      # the same place as on a full buy is the same dot, and one it had before stays
                holdstats.add(o['holds'],b,sd,B[keep],[meta[i] for i in keep],win[keep])
                print('##',m,b,sd,o['rounds'],'rounds,',o['later'],'still open at 46 s',flush=True)
                for s in o['holds']: print('  ',' ' if s.get('kept') else '*',sd,f"{s['when']:5s} {s['place']:16s}",f"early {s['early']:.2f} late {s['late']:.2f}" if sd=='ct' else f"{s['share']:.2f}"+(f" of {s['plants']} plants" if 'plants' in s else ' of rounds'),f"won {s['win']:.2f} (all {s['base']:.2f}) kd {s['kd']:.2f} surv {s['surv']:.2f}",f"({s['x']:.0f}, {s['y']:.0f}, {s['z']:.0f})")
            del B
        holdstats.throws(m,out)
        json.dump(out,open(f'data/holds/{m}.json','w'))
