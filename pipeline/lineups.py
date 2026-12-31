"""For each start position: which grenades pros throw from it, how the round goes, and an exact repeatable throw."""
import sys; sys.path.insert(0,'code')
from common import *
import glob, json, os
os.environ.setdefault('POLARS_MAX_THREADS','3')
from scipy.spatial import cKDTree
RAD={'smoke':130,'molotov':140,'flash':230,'he':190}
def modes(X,r,minn):
    """greedy densest-ball clustering"""
    t=cKDTree(X); nb=t.query_ball_point(X,r); free=np.ones(len(X),bool); lab=-np.ones(len(X),int); c=0
    cnt=np.array([len(a) for a in nb])
    while True:
        cur=np.where(free,cnt,0); i=int(cur.argmax())
        if cur[i]<minn: break
        m=np.array([a for a in nb[i] if free[a]]); 
        if len(m)<minn: cnt[i]=0; free_i=free[i]; cnt[i]=0; 
        if len(m)>=minn:
            lab[m]=c; c+=1; free[m]=False
            for a in m: 
                for b in nb[a]: cnt[b]-=1
    return lab,c
def strength(v): return 'right' if v<320 else 'both' if v<560 else 'left'
def load_raw():
    fs=[f for f in glob.glob('data/throws_*.parquet') if '_test' not in f]
    d=pl.concat([pl.read_parquet(f) for f in fs]).with_columns(match_id=pl.col('key').str.extract(r'^(\d+)'),map_name=pl.col('key').str.extract(r'(de_\w+)$'),steamid=pl.col('steamid').cast(pl.String))
    eff=pl.col('pitch')-(90-pl.col('pitch').abs())/9
    d=d.with_columns(dz=pl.col('z0')-pl.col('pz')-64+22*(eff*np.pi/180).sin())
    d=d.with_columns(crouch=(~pl.col('jump'))&(pl.col('dz')<-11))
    return d.unique(['key','rn','steamid','type','t'])
def run(mp):
    R=rounds(); pos=json.load(open('data/positions.json')); A=pl.read_parquet('data/assign.parquet')
    U=pl.read_parquet(C+'utility.parquet')
    U=U.join(A.select('map_uid','real_round','steamid','side','map_name','c'),on=['map_uid','real_round','steamid']).join(R.select('map_uid','real_round','winner_side','match_id','event_name'),on=['map_uid','real_round'])
    U=U.filter(pl.col('t_throw')<=75).unique(['map_uid','real_round','steamid','type','t_throw'])
    raw=load_raw(); 0 and print('raw throws',raw.height,raw['map_name'].value_counts(sort=True).rows())
    names=dict(pl.read_parquet(C+'players.parquet').select('steamid','name').iter_rows())
    maps={r[0]:r[1:] for r in pl.read_parquet(C+'maps.parquet').select(pl.col('match_id').cast(pl.String)+'/'+pl.col('map_name'),'team1_slug','team2_slug','event_name').iter_rows()}
    PL=pl.scan_parquet(C+'positions.parquet').select('map_name','X','Y','Z','place').drop_nulls().collect()
    out={}
    for key,info in pos.items():
        if key.split('|')[0]!=mp: continue
        mp,side=key.split('|'); g=U.filter((pl.col('map_name')==mp)&(pl.col('side')==side)); rw=raw.filter((pl.col('map_name')==mp)&(pl.col('side')==side))
        q=PL.filter(pl.col('map_name')==mp); q=q.sample(min(80000,q.height),seed=1); tp=cKDTree(q.select('X','Y','Z').to_numpy()); pn=q['place'].to_list()
        def place(x,y,z):
            d,i=tp.query([x,y,z],k=25); c={}
            for a in i: c[pn[a]]=c.get(pn[a],0)+1
            return max(c,key=c.get)
        rtree={}
        for ty in RAD:
            r=rw.filter(pl.col('type')==ty); rtree[ty]=(r,r.select('x','y','z').to_numpy() if r.height else None)
        for p in info['pos']:
            res=[]; gp=g.filter(pl.col('c')==p['c']); n=p['n_player']; base=p['win']
            for ty in RAD:
                q=gp.filter(pl.col('type')==ty); minn=max(6,round(.012*n))
                if q.height<minn: continue
                X=q.select('x','y','z').to_numpy().astype(float); lab,k=modes(X*[1,1,.8],RAD[ty],minn)
                for c in range(k):
                    m=q.filter(pl.Series(lab==c)); rr=m.unique(['map_uid','real_round']); nt=rr.height
                    w=(rr['winner_side']==side).mean(); se=np.sqrt(base*(1-base)/nt); lift=w-base; adj=lift*.02**2/(.02**2+se**2)
                    med=m.select(pl.col('x','y','z').median()).row(0); th=m.select(pl.col('x0','y0').median()).row(0)
                    # aim: raw throws landing here from this area, any round
                    r,L=rtree[ty]
                    if L is None: continue
                    near=np.linalg.norm((L-np.array(med))*[1,1,.8],axis=1)<RAD[ty]
                    thr=m.select('x0','y0').to_numpy(); near&=cKDTree(thr).query(r.select('x0','y0').to_numpy())[0]<45
                    e=r.filter(pl.Series(near))
                    if e.height<2: continue
                    # same stand spot + same aim + same technique = the lineup pros repeat
                    e=e.with_columns(bx=pl.when(pl.col('stx').is_not_null()&(pl.col('ground_speed')>60)).then(pl.col('sx')).otherwise(pl.col('sx')))
                    F=np.c_[e['sx']/14,e['sy']/14,e['sz']/20,e['pitch']/1.4,np.cos(np.radians(e['yaw'].to_numpy()))*57.3/1.4,np.sin(np.radians(e['yaw'].to_numpy()))*57.3/1.4,e['jump'].to_numpy()*3.,np.array([dict(left=0,both=1,right=2)[strength(v)] for v in e['strength_v']])*3.,e['crouch'].to_numpy()*2.,e['ground_speed']/90]
                    tt=cKDTree(F); nb=tt.query_ball_point(F,1.6); who=e['steamid'].to_list()
                    still=(e['ground_speed']<12).to_numpy()
                    sc=[len(set(who[a] for a in b))+.3*len(b)+(1.0 if still[i] else 0) for i,b in enumerate(nb)]
                    i=int(np.argmax(sc)); b=nb[i]
                    # medoid of the repeated group
                    i=b[int(np.argmin(np.linalg.norm(F[b]-np.median(F[b],axis=0),axis=1)))]; ex=e.row(i,named=True)
                    if len(b)<3 or len(set(who[a] for a in b))<2: continue
                    gl=e.select('x','y','z').to_numpy()[b]; spread=float(np.median(np.linalg.norm(gl-np.array([ex['x'],ex['y'],ex['z']]),axis=1)))
                    rd=None
                    if ex['ground_speed']>=12 and ex['stx'] is not None and np.hypot(ex['sx']-ex['stx'],ex['sy']-ex['sty'])>4:
                        a=(np.degrees(np.arctan2(ex['sy']-ex['sty'],ex['sx']-ex['stx']))-ex['yaw']+180)%360-180; rd=['forward','forward-left','left','back-left','back','back-right','right','forward-right'][int(round(a/45))%8]
                    mv='stand' if ex['ground_speed']<12 else 'walk' if ex['ground_speed']<140 else 'run'
                    P=np.array(ex['path']).reshape(-1,3); P=P[np.unique(np.linspace(0,len(P)-1,min(len(P),26)).round().astype(int))]
                    t1=maps.get(ex['key'].split('/')[0]+'/'+mp)
                    res.append(dict(type=ty,uses=nt,share=nt/n,win=w,lift=lift,lift_adj=adj,ci=1.96*se,t=float(m['t_throw'].median()),t25=float(m['t_throw'].quantile(.25)),t75=float(m['t_throw'].quantile(.75)),
                        stand=[ex['sx'],ex['sy'],ex['sz']],runup=[ex['stx'],ex['sty'],ex['stz']] if mv!='stand' and ex['stx'] is not None else None,pitch=ex['pitch'],yaw=ex['yaw'],btn=strength(ex['strength_v']),jump=ex['jump'],crouch=ex['crouch'],move=mv,dir=rd,speed=ex['ground_speed'],
                        fly=ex['fly'],land=[ex['x'],ex['y'],ex['z']],path=P.ravel().tolist(),repeat=len(b),players=len(set(who[a] for a in b)),raw=e.height,spread=round(spread,1),
                        stand_place=place(ex['sx'],ex['sy'],ex['sz']),land_place=place(ex['x'],ex['y'],ex['z']),
                        ex=dict(player=names.get(ex['steamid']),teams=t1[:2] if t1 else None,event=t1[2] if t1 else None,round=ex['rn'],t=ex['t'],match=ex['key'].split('/')[0])))
            if res:
                mx=max(r['share'] for r in res)
                for r in res: r['score']=round(100*(.5*(r['share']/mx)**.5+.25*np.clip(.5+r['lift_adj']/.05,0,1)+.25*min(1,r['players']/6)*(1 if r['move']=='stand' else .6)))
            res.sort(key=lambda r:-r['score']); pick=[]; cap=dict(smoke=4,molotov=3,flash=3,he=2); k={}
            for r in res:
                if k.get(r['type'],0)<cap[r['type']] and len(pick)<9: pick.append(r); k[r['type']]=k.get(r['type'],0)+1
            out[f"{key}|{p['c']}"]=pick
        print(key,[len(out[f"{key}|{p['c']}"]) for p in info['pos'][:10]])
    return out
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    out={}
    with ProcessPoolExecutor(5) as ex:
        for o in ex.map(run,sorted(ERA)): out.update(o)
    json.dump(out,open('data/lineups.json','w'))
