"""Molotovs whose fire burns where no player ever is: thrown to stop something flying past, not to burn anyone. Usage (from F:/cs2-data): python code/roofire.py <map>..."""
import os,sys; os.environ.setdefault('POLARS_MAX_THREADS','3')
import glob,json,polars as pl,numpy as np
from scipy.spatial import cKDTree
S3=json.load(open('data/site3.json')); AD=json.load(open('next/add/add_site3.json')); ps=pl.scan_parquet('data/clean/positions.parquet'); cols=ps.collect_schema().names(); mc=next(c for c in('map','map_name','m') if c in cols) if any(c in cols for c in('map','map_name','m')) else None
for mp in sys.argv[1:]:
    m='de_'+mp; q=ps.filter(pl.col(mc)==m) if mc else ps.filter(pl.col('key').str.ends_with(m)); g=q.filter(pl.col('alive')).select((pl.col(c)/24).round().cast(pl.Int32).alias(c) for c in'XYZ').drop_nulls().unique().collect(engine='streaming').to_numpy()*24.; T=cKDTree(g*[1,1,1.2])
    A=pl.concat([pl.scan_parquet(f).filter(pl.col('type').is_in(['smoke','molotov'])&pl.col('key').str.ends_with(m)).select('key','rn','type','side','t','fly','x','y','z',pl.col('steamid').cast(pl.String),path=pl.col('path').cast(pl.List(pl.Float64))).collect() for f in glob.glob('data/throws_*.parquet') if '_test' not in f],how='diagonal_relaxed').unique(['key','rn','steamid','type','t']); M=A.filter(pl.col('type')=='molotov'); F=M.select('x','y','z').to_numpy()
    # an air burst falls up to about 130 units before it goes out, so look for players that far below as well
    d=np.minimum(T.query(F*[1,1,1.2])[0],np.min([T.query((F-[0,0,k])*[1,1,1.2])[0] for k in(40,80,120)],0)); off=np.nonzero(d>110)[0]; print(f'== {mp}: {len(F)} molotovs, {len(off)} burn where nobody goes',flush=True)
    S=A.filter(pl.col('type')=='smoke'); sp={}
    for k,r,sd,t,fl,p in S.select('key','rn','side','t','fly','path').iter_rows(): sp.setdefault((k,r),[]).append((sd,t,fl,np.array(p[:len(p)//3*3]).reshape(-1,3)))
    left=list(off); N=cKDTree(F)
    while left:
        L=set(left); b=max(([j for j in N.query_ball_point(F[i],110) if j in L] for i in left),key=len); left=[j for j in left if j not in b]; r=M[list(map(int,b))]; n=r['steamid'].n_unique()
        for sd in('ct','t'):
            e=r.filter(pl.col('side')==sd); n=e['steamid'].n_unique()
            if e.height<4 or n<2: continue
            f=e.select('x','y','z').median().row(0); seen=hit=0
            for k,rn,t,fl in e.select('key','rn','t','fly').iter_rows():
                z=[w for w in sp.get((k,rn),[]) if w[0]!=sd and len(w[3])>3 and (np.linalg.norm((w[3]-f)*[1,1,.45],axis=1)<170).any()]
                seen+=bool(z); hit+=any(t+fl-.3<w[1]+w[2]<t+fl+7.6 and np.hypot(*(w[3][-1]-f)[:2])<230 and np.linalg.norm(w[3][-2]-w[3][-3])*64/6>120 for w in z)
            ids=[l['id']+a for X,a in((S3,''),(AD,'*')) for l in X[m]['lineups'] if l['type']=='molotov' and l['side']==sd and np.linalg.norm(np.subtract(l['land'],f))<160]
            print(f"  {sd} fire {[round(v) for v in f]} {e.height}x{n}p at {e['t'].median():.0f} s, burst in air {float((e['fly']>=1.95).mean()):.0%} | enemy smoke passes it in {seen} rounds, stopped in {hit} | {' '.join(ids[:5])}",flush=True)
