"""The view usually held from every small dot (data/holds), and the smokes that are usually up in it.
Usage (from F:/cs2-data): python code/holdviews.py [maps]  ->  data/holdviews/<map>_raw.json, after looks.py and holds.py; then render/smokesight.mjs <map> and holdsmokes.py
Only moments with something open in front of the crosshair count: a player tucked in behind a wall is waiting, not holding an angle.
View: everyone who holds the dot as holds.py counts it. Each round counts once, shared over the half seconds held, so one long hold does not outvote ten others. The view is the densest 12 degrees, and the
picture is taken from a real player's place and angles: the one nearest the middle of that view.
Smokes: of the time the view is held, how much has a smoke up from the same place on the map, inside the picture. Smokes within 170 units of each other are one place."""
import sys,subprocess; sys.path.insert(0,'code')
from holds import *
OPEN=350; NEARBY,CONE,PIC,SAME=120,12,(48,29),170       # units from the dot; degrees of a view; half the picture in degrees; units between smokes that block the same place
def views(m,meta,n):
    ix=pl.DataFrame([(a['key'],a['rn'],i) for i,a in enumerate(meta)],schema={'key':pl.String,'rn':pl.Int32,'i':pl.Int64},orient='row'); who=pl.DataFrame([(i,s,j) for i,a in enumerate(meta) for j,s in enumerate(a['ids'])],schema={'i':pl.Int64,'steamid':pl.String,'j':pl.Int64},orient='row'); V=np.full((n,N,10,2),np.nan,np.float32)
    for f in sorted(glob.glob('data/looks/*.parquet')):
        d=pl.scan_parquet(f).join(ix.lazy(),on=['key','rn']).join(who.lazy(),on=['i','steamid']).filter(pl.col('f')<N).collect(); V[d['i'].to_numpy(),d['f'].to_numpy(),d['j'].to_numpy()]=d.select('pitch','yaw').to_numpy()
    s=pl.scan_parquet('data/smokes/*.parquet').join(ix.lazy(),on=['key','rn']).collect(); SM={}
    for i,a,b,x,y,z in s.select('i','a','b','X','Y','Z').iter_rows(): SM.setdefault(i,[]).append((a/4,b/4,x,y,z))
    return V,SM
def unit(p,y): p,y=np.radians(p),np.radians(y); return np.stack([np.cos(p)*np.cos(y),np.cos(p)*np.sin(y),-np.sin(p)],-1)
def inside(x,pitch,yaw,s):     # is the smoke, a ball 150 units wide each way, at least partly in the middle part of the picture?
    d=np.array([s[2]-x[0],s[3]-x[1],s[4]+60-(x[2]+64)]); r=np.linalg.norm(d); w=np.degrees(np.arctan2(150,r)) if r>150 else 90; y=(np.degrees(np.arctan2(d[1],d[0]))-yaw+180)%360-180; p=-np.degrees(np.arctan2(d[2],np.hypot(d[0],d[1])))-pitch; return abs(y)<PIC[0]-10+w*.5 and abs(p)<PIC[1]-5+w*.5
def view(X,U,A,r,w):
    best=max(range(0,len(U),max(1,len(U)//1500)),key=lambda k:w[(U@U[k])>np.cos(np.radians(CONE))].sum()); c=U[best]
    for _ in range(5): z=(U@c)>np.cos(np.radians(CONE)); c=(U[z]*w[z,None]).sum(0); c/=np.linalg.norm(c)
    return c,z
def cluster(up,w,r):     # smokes that land in one place, most used first: [(middle, member numbers)]
    P=np.array([s[2:] for _,s in up]).reshape(-1,3); js=np.array([j for j,_ in up],int); free=np.ones(len(up),bool); out=[]
    while free.any() and len(out)<40:
        I=np.flatnonzero(free); best=max(I[::max(1,len(I)//300)],key=lambda i:w[np.unique(js[I[np.linalg.norm(P[I]-P[i],axis=1)<SAME]])].sum()); c=np.median(P[I[np.linalg.norm(P[I]-P[best],axis=1)<SAME]],axis=0); g=I[np.linalg.norm(P[I]-c,axis=1)<SAME*1.1]
        if not len(g): g=np.array([best]); c=P[best]
        free[g]=False; real=P[g[np.linalg.norm(P[g]-c,axis=1).argmin()]]; out.append((real,np.unique(js[g])))          # a place a smoke really landed
    return out
def one(h,B,V,SM,H,off,far=None,no=()):
    r,f,p=np.nonzero(H); X=B[r,f,p+off,:3]; at=np.array([h['x'],h['y'],h['z']]); q=np.linalg.norm((X-at)*W,axis=1)
    for lim in (NEARBY,R_):
        z=q<=lim
        if len(np.unique(r[z]))>=12: break
    r,f,p,X,q=r[z],f[z],p[z],X[z],q[z]; A=V[r,f,p+off]; z=~np.isnan(A[:,0]); r,f,p,X,A,q=r[z],f[z],p[z],X[z],A[z],q[z]
    if far is None: return np.concatenate([X,A],1).astype(np.float32)
    waiting=0; z=(far>=OPEN)&(A[:,0]>-20)&(A[:,0]<25)          # up at the sky is lining up a grenade, down at the floor is waiting
    for w,lim in no: z&=(abs((A[:,1]-w+180)%360-180)>lim)          # seen in the picture: a crate or barrels the map model lacks          # tucked in and facing a wall is waiting, not holding an angle
    if len(np.unique(r[z]))>=max(5,.15*len(np.unique(r))): waiting=float(1-(z/np.bincount(r)[r]).sum()/len(np.unique(r))); r,f,p,X,A,q=r[z],f[z],p[z],X[z],A[z],q[z]
    else: waiting=1.
    U=unit(A[:,0],A[:,1]); w=1/np.bincount(r)[r]; R=len(np.unique(r)); out=[]; left=np.ones(len(U),bool)
    for _ in range(2):          # the usual view, and a second one where players are split
        if left.sum()<4: break
        I=np.flatnonzero(left); c,z=view(X[I],U[I],A[I],r[I],w[I]); k=I[z]; a=np.degrees(np.arccos(np.clip(U[k]@c,-1,1))); e=k[np.argmin(a*3+q[k]*.25)]; share=float(w[k].sum()/R); left&=(U@c)<np.cos(np.radians(25))
        if out and (share<.2 or share<.6*out[0]['share']): break
        up=[(j,s) for j in k for s in SM.get(int(r[j]),[]) if s[0]+2<=f[j]<=s[1]-3 and inside(X[e],A[e,0],A[e,1],s)]; C_=cluster(up,w,r); num={int(j):n for n,j in enumerate(k)}
        out.append(dict(rounds=int(len(np.unique(r[k]))),share=round(share,3),me=[round(float(v),2) for v in (*X[e],*A[e])],w=[round(float(v),5) for v in w[k]],r=[int(v) for v in r[k]],smokes=[dict(at=[round(float(v),1) for v in c],on=[num[int(j)] for j in g]) for c,g in C_]))
    return dict(rounds=R,waiting=round(waiting,2),views=out)
if __name__=='__main__':
    os.makedirs('data/holdviews',exist_ok=True); A=rounds(); over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}
    E=pl.read_parquet(C+'events.parquet'); plant={(u,r):(t,s) for u,r,t,s in E.filter(pl.col('type')=='plant').select('map_uid','real_round','time','site').iter_rows()}; end={(u,r):t for u,r,t in E.filter(pl.col('type')=='end').select('map_uid','real_round','time').iter_rows()}
    from buys import classes
    KB={(u,r,s):b for u,r,s,b in classes(A).select('map_uid','real_round','side','buy').iter_rows()}; STAGE=os.environ.get('STAGE','')      # rays or views: one half, where node runs somewhere else
    NO=json.load(open('data/holdviews/blocked.json')) if os.path.exists('data/holdviews/blocked.json') else {}
    for m in sys.argv[1:] or sorted(os.path.basename(f)[:-5] for f in glob.glob('data/holds/*.json')):
        S=json.load(open(f'data/holds/{m}.json')); out={}; had=set(); rays=[]; far=np.fromfile(f'data/holdviews/{m}.reach',np.float32) if STAGE=='views' else None; at=0
        for d,bs in(('contact',['full']),('contact_rest',['half','eco','pistol'])):
            L=[(b,sd,h) for b in bs for sd in('ct','t') for h in (S[sd] if b=='full' else S.get('buys',{}).get(b,{}).get(sd,{}).get('holds',[])) if (k:=f"{sd}-{h['when']}-{round(h['x'])}_{round(h['y'])}") not in had and not had.add(k)]      # a dot that several buys share is seen on the first of them
            if not L: continue
            meta=json.load(open(f'data/{d}/{m}.json')); B,dec=load(m,meta,over); V,SM=views(m,meta,len(meta)); K=[(a['map_uid'],a['real_round']) for a in meta]; hs=np.arange(N); up=B[...,3]>0; und=hs[None]<dec[:,None]; jobs=[]; H={}
            def held_(sd,w):
                if (sd,w) in H: return H[sd,w]
                D,u=(B[:,:,:5],up[:,:,:5]) if sd=='ct' else (B[:,:,5:],up[:,:,5:])
                if w in 'AB':
                    on_=np.array([plant.get(k,(999,''))[1]==w and plant[k][0]<=103 for k in K]); pt=np.array([plant.get(k,(999,''))[0] for k in K])*2; et=np.array([end.get(k,999) for k in K])*2; z=(up[:,:,:5].any(2)&(hs>=pt[:,None]+6)&(hs<et[:,None]))&on_[:,None]
                else: z=und&{'early':(hs>=16)&(hs<80),'late':hs>=80,'wait':hs>=16}[w]
                H[sd,w]=holds(D,u&z[:,:,None]); return H[sd,w]
            for b,sd,h in L:
                G=held_(sd,h['when']); mine=G if b=='full' else G&np.array([KB.get((*k,sd))==b for k in K])[:,None,None]; jobs.append((f"{sd}-{h['when']}-{round(h['x'])}_{round(h['y'])}",h,mine,0 if sd=='ct' else 5))
            if STAGE!='views': P=[one(h,B,V,SM,H_,off) for _,h,H_,off in jobs]; rays+=P
            if STAGE=='rays': continue
            if STAGE=='': np.concatenate(P).tofile(f'data/holdviews/{m}.rays'); subprocess.run(['node','reach.mjs',m[3:]],cwd='render',check=True); far=np.fromfile(f'data/holdviews/{m}.reach',np.float32); at=0
            for k,h,H_,off in jobs: q=len(one(h,B,V,SM,H_,off)); out[k]=one(h,B,V,SM,H_,off,far[at:at+q],NO.get(f'{m[3:]}|{k}',())); at+=q
            del B,V
        if STAGE=='rays': np.concatenate(rays).tofile(f'data/holdviews/{m}.rays'); print(m,sum(map(len,rays)),'rays',flush=True); continue
        json.dump(out,open(f'data/holdviews/{m}_raw.json','w')); print(m,len(out),'dots','mostly waiting:',[k for k,v in out.items() if v['waiting']>.6],sum(len(v['views']) for v in out.values()),'views',flush=True)
