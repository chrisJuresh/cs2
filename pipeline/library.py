"""Every grenade lineup pros repeat, per map and side: same spot, same aim, same technique, thrown by several players.
Nothing is dropped for being the fifth smoke of a position or for landing where another one lands; only near-copies of the same throw are merged.
Usage (from F:/cs2-data): python code/library.py            ->  data/library.json"""
import sys; sys.path.insert(0,'code')
from lineups import *          # load_raw, strength
import re, subprocess
from scipy.spatial import cKDTree
MIN_PROS,MIN_REP=3,4           # a lineup needs three different pros and four throws
def features(e):
    yw=np.radians(e['yaw'].to_numpy()); st=e['strength_v'].to_numpy()
    return np.c_[e['sx']/14,e['sy']/14,e['sz']/20,e['pitch']/1.2,np.cos(yw)*57.3/1.2,np.sin(yw)*57.3/1.2,e['jump'].to_numpy()*3.,np.where(st<320,2,np.where(st<560,1,0))*3.,e['crouch'].to_numpy()*2.,e['ground_speed']/90]
def spawns(m):
    t=open(f'data/spawns/{m}.json').read(); return json.loads(t)
def run(m):
    raw=pl.read_parquet(f'data/throws_by_map/{m}.parquet').filter((pl.col('t')>=0)&(pl.col('fly')<9)); SP=spawns(m); out=[]
    for side in('ct','t'):
        sp=np.array(SP[side])
        for ty in RAD:
            e=raw.filter((pl.col('side')==side)&(pl.col('type')==ty)); 
            if e.height<5: continue
            F=features(e); who=e['steamid'].to_numpy(); L=e.select('x','y','z').to_numpy(); S=e.select('sx','sy','sz').to_numpy(); T=e['t'].to_numpy(); gs=e['ground_speed'].to_numpy()
            nb=cKDTree(F).query_ball_point(F,1.6); free=np.ones(len(F),bool); cnt=np.array([len(b) for b in nb]); got=[]
            while True:
                i=int(np.where(free,cnt,0).argmax()); 
                if not free[i] or cnt[i]<MIN_REP: break
                b=np.array([a for a in nb[i] if free[a]])
                if len(b)<MIN_REP: cnt[i]=0; free[i]=False; continue
                free[b]=False
                for a in b:
                    for c in nb[a]: cnt[c]-=1
                # one aim can still land in two places (bounces): keep the main landing spot
                md=np.median(L[b],axis=0); near=np.linalg.norm((L[b]-md)*[1,1,.8],axis=1)<RAD[ty]
                k=b[near]; pros=len(set(who[k]))
                if len(k)<MIN_REP or pros<MIN_PROS: continue
                j=k[int(np.argmin(np.linalg.norm(F[k]-np.median(F[k],axis=0),axis=1)+np.linalg.norm(L[k]-np.median(L[k],axis=0),axis=1)/120))]
                got.append(dict(row=int(j),rep=len(k),pros=pros,spread=float(np.median(np.linalg.norm(L[k]-L[j],axis=1))),t=np.quantile(T[k],[.25,.5,.75]).tolist(),hit=float(near.mean()),tick=[int(a) for a in k[:40]]))
            # near-copies: same landing, same technique, standing within 45 units. A different spawn or corner stays separate.
            got.sort(key=lambda g:-g['rep']); keep=[]
            for g in got:
                a=g['row']; dup=None
                for h in keep:
                    b=h['row']
                    if np.linalg.norm((L[a]-L[b])*[1,1,.8])<RAD[ty]*.8 and np.linalg.norm(S[a]-S[b])<45: dup=h; break
                if dup: dup['rep_all']=dup.get('rep_all',dup['rep'])+g['rep']; continue
                keep.append(g)
            for g in keep:
                r=e.row(g['row'],named=True); rd=None; mv='stand' if r['ground_speed']<12 else 'walk' if r['ground_speed']<140 else 'run'
                if mv!='stand' and r['stx'] is not None and np.hypot(r['sx']-r['stx'],r['sy']-r['sty'])>4:
                    a=(np.degrees(np.arctan2(r['sy']-r['sty'],r['sx']-r['stx']))-r['yaw']+180)%360-180; rd=['forward','forward-left','left','back-left','back','back-right','right','forward-right'][int(round(a/45))%8]
                o=[r['stx'],r['sty'],r['stz']] if mv!='stand' and r['stx'] is not None else [r['sx'],r['sy'],r['sz']]
                d=np.linalg.norm(sp[:,:2]-np.array(o[:2]),axis=1); s=int(d.argmin()); P=np.array(r['path']).reshape(-1,3); P=P[np.unique(np.linspace(0,len(P)-1,min(len(P),26)).round().astype(int))]
                out.append(dict(map=m,side=side,type=ty,stand=[r['sx'],r['sy'],r['sz']],runup=[r['stx'],r['sty'],r['stz']] if mv!='stand' and r['stx'] is not None else None,pitch=r['pitch'],yaw=r['yaw'],btn=strength(r['strength_v']),jump=r['jump'],crouch=r['crouch'],move=mv,dir=rd,speed=r['ground_speed'],
                    fly=r['fly'],land=[r['x'],r['y'],r['z']],path=P.ravel().tolist(),repeat=g.get('rep_all',g['rep']),players=g['pros'],spread=round(g['spread'],1),hit=round(g['hit'],2),t=g['t'][1],t25=g['t'][0],t75=g['t'][2],
                    spawn=(s+1 if d[s]<30 and g['t'][1]<4 else None),key=r['key'],rn=r['rn'],steamid=r['steamid'],at=r['t']))
    return m,out
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    ms=sys.argv[1:] or sorted(ERA); res={}
    if not os.path.exists('data/throws_by_map'):
        os.makedirs('data/throws_by_map'); d=load_raw()
        for (m,),q in d.group_by(['map_name']): q.write_parquet(f'data/throws_by_map/{m}.parquet')
    with ProcessPoolExecutor(4) as ex:
        for m,o in ex.map(run,ms):
            res[m]=o; c={}
            for l in o: c[l['side'],l['type']]=c.get((l['side'],l['type']),0)+1
            print(m,len(o),c,'spawn',sum(l['spawn'] is not None for l in o),flush=True)
    json.dump(res,open('data/library.json','w'))
