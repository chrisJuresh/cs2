"""How pros most often peek from every numbered position, and which real round shows it best.
For each first contact: the path of the last three seconds, relative to where the player ends up, and the turn of the view. The most common peek is where those paths lie closest together.
A position shows an AWP when it is the most common gun among the players who hold the spot (there for three seconds before the enemy appears) and at least AWP_ of everyone there has one,
or when it is simply the most common gun. Then only rounds with an AWP count, and only rounds with a rifle otherwise.
Usage (from F:/cs2-data), after buys.py: python code/peeks.py <map> --look  ->  data/peeks/<map>_raw.json, every smoke and fire in view in the real rounds; then render/seenall.mjs <map> data/peeks/<map>_raw.json checks them against the walls;
  then python code/peeks.py <map> [current.json]  ->  data/peeks/<map>.json: the gun, how often each kind of peek happens, up to 12 real rounds, and how close the clip on the site (current.json) is, and data/peeks/film_<map>.json: the rounds to film.
Where more than half of the rounds have a smoke or fire in view, only rounds that had it up are filmed, like always_pick.py decides for the lineups."""
import sys; sys.path.insert(0,'code')
from common import *
import json,glob,math,collections
from always import inside,look
from always_pick import group,USUAL,PART,FIRE,LEAST
AWP_=.35; N=601; BACK=(4,8,12,16,24); RIFLE=('rifle','cheap rifle'); KEEP=12; TAKES=5
def kind(p,c):     # what the feet do in the last second before the enemy appears, seen from where the player looks
    d=p[c,:2]-p[c-8,:2]; L=np.hypot(*d); walked=np.hypot(*np.diff(p[c-8:c+1,:2],axis=0).T).sum()
    if walked<25: return 'still'
    if L<20: return 'jiggle'
    a=(math.degrees(math.atan2(d[1],d[0]))-p[c,4]+180)%360-180; return 'forward' if abs(a)<=35 else 'back' if abs(a)>=145 else 'left' if a>0 else 'right'
held=lambda x:bool(np.hypot(*(x[4][8:33,:2]-x[4][32,:2]).T).max()<130)     # on the spot for three seconds before the enemy appears
def shape(p,c):
    y=np.unwrap(np.radians(p[:c+1,4])); f=[(p[c-k,:2]-p[c,:2])*w for k,w in zip(BACK,(1.6,1.2,.9,.7,.45))]; v=[np.array([math.degrees(y[c-k]-y[c])*.5]) for k in(4,8,16)]; return np.concatenate([p[c,:2]*.6,[p[c,2]*.8],[60*math.cos(y[c]),60*math.sin(y[c])],*f,*v])
def smokes(m,mk):     # what is up when, and which smokes and fires a position usually has in view
    f=f'data/peeks/{m}_raw.json'; want={}; U=collections.defaultdict(list)
    for i,v in (json.load(open(f)) if os.path.exists(f) and '--look' not in sys.argv else {}).items():
        v=v['aim']; S=[s for s in v['smokes'] if s['seen']>=(PART if s['kind']=='smoke' else FIRE)]; on={j for s in S for j in s['on']}
        if v['n']>=LEAST and sum(v['w'][j] for j in on)/sum(v['w'])>USUAL: want[i]=[dict(kind=s['kind'],at=s['at']) for s in group(v,S)]
    for u,r,k,a,b,x,y,z in pl.scan_parquet(C+'utility.parquet').filter(pl.col('map_uid').str.ends_with(mk)&pl.col('type').is_in(['smoke','molotov'])).select('map_uid','real_round','type','t_start','t_end','x','y','z').drop_nulls().collect().iter_rows(): U[u,r].append((k,a,b,x,y,z))
    return want,U
def clear_of(eye,foe,S):
    a=np.array(eye)+[0,0,62]
    for h in(20,60):
        b=np.array(foe)+[0,0,h]; d=b-a
        for s in S:
            if s[0]=='smoke':
                c=np.array(s[3:6])+[0,0,60]; t=max(0,min(1,((c-a)@d)/(d@d))); q=a+t*d-c; q[2]*=1.25
                if np.linalg.norm(q)<165: return False
    return True
def main(m,cur):
    mk='de_'+m; B=json.load(open('data/buys.json'))[mk]; P=json.load(open('data/positions2.json')); out={}
    KIT=pl.concat([pl.read_parquet(f,columns=['key','rn','steamid','kind']) for f in sorted(glob.glob('data/kits/*.parquet'))],how='vertical_relaxed').with_columns(pl.col('rn').cast(pl.Int32),pl.col('steamid').cast(pl.String)).unique(['key','rn','steamid'],keep='first',maintain_order=True)
    src={}
    for d in('contact_rest','contact'):
        if os.path.exists(f'data/{d}/{mk}.json'): meta=json.load(open(f'data/{d}/{mk}.json')); src[d]=(meta,np.memmap(f'data/{d}/{mk}.bin',np.float32,'r',shape=(len(meta),N,10,6)))
    ix={(a['map_uid'],a['real_round']):(d,i) for d,(meta,_) in src.items() for i,a in enumerate(meta)}; keys={(a['key'],int(a['rn'])) for meta,_ in src.values() for a in meta}
    K={(k,r,s):g for k,r,s,g in KIT.filter(pl.col('key').is_in(list({k for k,_ in keys}))).iter_rows()}
    A=pl.concat([pl.read_parquet('data/assign2.parquet').filter(pl.col('map_name')==mk).select('map_uid','real_round','steamid','side','c','t').cast({'c':pl.Int64}),pl.read_parquet('data/assign_buys.parquet').filter((pl.col('map_name')==mk)&pl.col('c').is_between(100,199)).select('map_uid','real_round','steamid','side','c','t').cast({'c':pl.Int64})]).unique(maintain_order=True)
    foe={}
    for d in src:
        for f in glob.glob(f'data/{d}/{m}_contacts*.json'):
            for c in json.load(open(f)): foe[c[0],c[1],str(c[2])]=c
    want,U=smokes(m,mk); film={}; raw={}
    for sd in('ct','t'):
        hold={p['c']:p.get('hold') for p in P[f'{mk}|{sd}']['pos']}
        for p in P[f'{mk}|{sd}']['pos']+B[sd]['extra']:
            c0=p['c']; rows=[]
            for u,r,s,t in A.filter((pl.col('side')==sd)&(pl.col('c')==c0)).select('map_uid','real_round','steamid','t').iter_rows():
                if (u,r) not in ix: continue
                d,i=ix[u,r]; meta,D=src[d]; ids=[str(q) for q in meta[i]['ids']]; s=str(s); f=round(t*8)
                if s not in ids or f<32: continue
                rows.append((u,r,s,t,np.array(D[i,f-32:min(N,f+9),ids.index(s)]),K.get((meta[i]['key'],int(meta[i]['rn']),s)) or 'pistol'))
            if len(rows)<8: print('few',m,sd,c0,len(rows)); continue
            G=collections.Counter(x[5] for x in rows); n=len(rows); awp=G['awp']/n; rif=sum(G[g] for g in RIFLE); HO=collections.Counter(x[5] for x in rows if held(x)); gun='awp' if G['awp']>rif or awp>=AWP_ and sum(HO.values())>=20 and HO['awp']>sum(HO[g] for g in RIFLE) else 'rifle'; fit=[x for x in rows if (x[5]=='awp' if gun=='awp' else x[5] in RIFLE)]; fit=fit if len(fit)>=8 else rows
            X=np.array([shape(x[4],32) for x in fit]); Q=np.linalg.norm(X[:,None]-X[None],axis=2); k=max(4,round(.15*len(fit))); near=np.sort(Q,axis=1)[:,min(k,len(fit)-1)]; order=np.argsort(near)
            kinds=collections.Counter(kind(x[4],32) for x in fit); top=kinds.most_common(1)[0][0]; often={a for a,b in kinds.items() if b>=.8*kinds[top]}; at=p.get('at') or [p[q] for q in 'xyz']; off=lambda j:math.dist(fit[j][4][32,:3],at); half=float(np.median(near)); cand=sorted((j for j in order if kind(fit[j][4],32) in often),key=lambda j:(near[j]>half,sum(off(j)>q for q in(120,180,250))))      # two kinds that are about as common: the one where the paths agree most. Of the better half, first the rounds from where players usually stand
            step=lambda x,b:float(np.hypot(*np.diff(x[4][32-b:33,:2],axis=0).T).sum())
            o=dict(n=n,guns={a:round(b/n,3) for a,b in G.most_common(4)},gun=gun,fit=len(fit),kinds={a:round(b/len(fit),3) for a,b in kinds.most_common()},top=top,at=at,hold=hold.get(c0),place=p['place'],walked1=round(float(np.median([step(x,8) for x in fit]))),walked3=round(float(np.median([step(x,24) for x in fit]))),
                passing=round(float(np.mean([step(x,16)>350 for x in rows])),3),waiting=round(float(np.mean([held(x) for x in rows])),3),holders={a:b for a,b in collections.Counter(x[5] for x in rows if held(x)).most_common(4)},
                ex=[dict(u=fit[j][0],r=fit[j][1],s=fit[j][2],t=fit[j][3],gun=fit[j][5],near=round(float(near[j]),1)) for j in cand[:KEEP]])
            # the real movement to film, four seconds before to one second after. Where a smoke or fire is usually up, from rounds that had it up and the enemy clear of it
            use=want.get(f'pos-{sd}-{c0}'); takes=[]
            for j in cand:
                if len(takes)==TAKES: break
                u,r,s,t=fit[j][:4]; c=foe.get((u,r,s)); d,i=ix[u,r]; meta,D=src[d]; ids=[str(q) for q in meta[i]['ids']]; pr=[]
                if not c or abs(c[4]-t)>.2 or str(c[10]) not in ids: continue
                f0=round(t*8); a,b=f0-32,min(N-1,f0+8); Pm=np.array(D[i,a:b+1,ids.index(s)]); Qm=np.array(D[i,a:b+1,ids.index(str(c[10]))]); ok=Pm[:,5]>0; n1=int(np.argmin(ok)) if not ok.all() else len(ok); al=Qm[:,5]>0; n2=int(np.argmin(al)) if not al.all() else len(al)
                if n1<=32 or n2<=32: continue
                if use:
                    up=[q for q in U.get((u,r),()) if q[1]+dict(smoke=1.2,molotov=.5)[q[0]]<=t<=q[2]-.6]; pose=c[5:10]
                    if not any(q[0]==w['kind'] and math.dist(q[3:6],w['at'])<200 for q in up for w in use) or not clear_of(pose[:3],c[11:14],up): continue
                    pr=[dict(kind=q[0],at=[round(float(w),1) for w in q[3:6]]) for q in up if inside(pose,np.array([q[3:6]]))[0]][:4]
                takes.append(dict(contact=32,me=np.round(Pm[:n1,:5],2).tolist(),foe=np.round(Qm[:min(n1,n2),:5],2).tolist(),gun=gun,kind=kind(fit[j][4],32),**({'props':pr} if pr else {})))
            for z,q in enumerate(takes): film[f'{m}|pos-{sd}-{c0}@{80+z}']=q
            if takes: w_=collections.Counter((x[0],x[1]) for x in fit); raw[f'pos-{sd}-{c0}']=dict(aim=look(takes[0]['me'][32],[((x[0],x[1]),x[3],1/w_[x[0],x[1]]) for x in fit],U,dict(smoke=1.2,molotov=.5)))
            o['takes']=len(takes); o['smoke']=bool(use)
            v=cur.get(f'{mk}|{sd}|{c0}')
            if v and v['contact']>=24:
                q=np.array([[*z,1] for z in v['me']],float); c=v['contact']; x=shape(q,c); d=np.sort(np.linalg.norm(X-x,axis=1)); mine=float(d[min(k,len(d)-1)]); o['clip']=dict(kind=kind(q,c),near=round(mine,1),better=round(float((near<mine).mean()),3),ok=bool(gun=='rifle' and kind(q,c) in often and (near<mine).mean()<=.5),path_ok=bool(kind(q,c) in often and (near<mine).mean()<=.5),ratio=round(mine/max(1e-6,float(np.median(near[order[:max(3,len(order)//10)]]))),2))
            elif v: o['clip']=dict(kind='short',near=None,better=None,ratio=None)
            out[f'{sd}-{c0}']=o
    os.makedirs('data/peeks',exist_ok=True)
    if '--look' in sys.argv: json.dump(raw,open(f'data/peeks/{m}_raw.json','w')); return print(m,'looked from',len(raw),flush=True)
    json.dump(out,open(f'data/peeks/{m}.json','w')); json.dump(film,open(f'data/peeks/film_{m}.json','w')); print(m,len(out),'positions',flush=True)
if __name__=='__main__': main(sys.argv[1],json.load(open(sys.argv[2])) if len(sys.argv)>2 and sys.argv[2]!='--look' else {})
