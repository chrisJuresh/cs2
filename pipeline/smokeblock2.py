"""Where each smoke that a fire stopped was heading: other smokes that passed the same point with the same speed and direction, and carried on.
Usage (from F:/cs2-data, after smokeblock.py): python code/smokeblock2.py <map>...  ->  data/smokeblock_<map>.json"""
import os,sys; os.environ.setdefault('POLARS_MAX_THREADS','3')
import glob,json,polars as pl,numpy as np
from scipy.spatial import cKDTree
S3=json.load(open('data/site3.json')); AD=json.load(open('next/add/add_site3.json')); ALL=json.load(open('data/smokeblock.json'))
for mp in sys.argv[1:]:
    m='de_'+mp; A=pl.concat([pl.scan_parquet(f).filter(pl.col('type').is_in(['smoke','molotov'])&pl.col('key').str.ends_with(m)).select('key','rn','type','side','t','fly','x','y','z',pl.col('steamid').cast(pl.String),path=pl.col('path').cast(pl.List(pl.Float64))).collect() for f in glob.glob('data/throws_*.parquet') if '_test' not in f],how='diagonal_relaxed').unique(['key','rn','steamid','type','t'])
    s=A.filter((pl.col('type')=='smoke')&(pl.col('path').list.len()>=12)); MO=A.filter(pl.col('type')=='molotov'); E=s.select('x','y','z').to_numpy(); pos=[]; vel=[]; own=[]; last=[]
    for i,p in enumerate(s['path'].to_list()):
        q=np.array(p[:len(p)//3*3]).reshape(-1,3); d=np.diff(q,axis=0)*64/6; n=len(d)-1; last.append((q[-3],d[-2])); pos.append(q[:n]); vel.append(d[:n]); own.append(np.full(n,i))
    row={(k,r,sid,round(t,3)):i for i,(k,r,sid,t) in enumerate(zip(s['key'],s['rn'],s['steamid'],s['t']))}; stop=np.array([np.linalg.norm(v)>120 for _,v in last]); O=np.concatenate(own); ok=~stop[O]; X=np.concatenate(pos)[ok]; Y=np.concatenate(vel)[ok]; O=O[ok]; T=cKDTree(np.c_[X/35,Y/70]); out=[]
    for o in ALL:
        if o['map']!=m or not o['enemy']: continue
        i=row.get((o['key'],o['rn'],o['by'],round(o['st'],3))); o['n']=0
        if i is not None:
            p,v=last[i]; w=np.unique(O[T.query_ball_point(np.r_[p/35,v/70],1.3)]); o['n']=len(w)
            if len(w)>=4:
                c=np.median(E[w],0); o['aimed']=[round(float(x)) for x in c]; o['short']=round(float(np.linalg.norm(E[i]-c))); o['agree']=round(float((np.linalg.norm(E[w]-c,axis=1)<150).mean()),2)
        out.append(o)
    json.dump(out,open(f'data/smokeblock_{mp}.json','w')); known=[o for o in out if o['n']>=4 and o['agree']>=.6]; far=[o for o in known if o['short']>=200]; print(f'== {mp}: {len(out)} stopped by an enemy fire, heading known for {len(known)}, {len(far)} stopped 200+ short',flush=True)
    left=list(range(len(far)))
    while left:
        near=lambda i:[j for j in left if far[j]['fside']==far[i]['fside'] and np.linalg.norm(np.subtract(far[j]['fire'],far[i]['fire']))<150]
        b=max((near(i) for i in left),key=len); left=[j for j in left if j not in b]; q=[far[j] for j in b]
        if len(q)<2 and mp!='ancient' and not q[0]['fire'][2]>2300: continue
        md=lambda k:[round(float(v)) for v in np.median([o[k] for o in q],0)]; f=md('fire'); e=MO.filter((pl.col('side')==q[0]['fside'])&((pl.col('x')-f[0])**2+(pl.col('y')-f[1])**2<120**2)&((pl.col('z')-f[2]).abs()<120)); ids=[l['id']+t for S,t in((S3,''),(AD,'*')) for l in S[m]['lineups'] if l['type']=='molotov' and l['side']==q[0]['fside'] and np.hypot(l['land'][0]-f[0],l['land'][1]-f[1])<120 and abs(l['land'][2]-f[2])<120]
        print(f"  {q[0]['fside']} fire {f} thrown {e.height}x{e['steamid'].n_unique()}p (burst in the air {float((e['fly']>=1.95).mean() or 0):.0%}) | stopped {len(q)} by {len({o['who'] for o in q})}p in {len({o['key'] for o in q})} maps | heading {md('aimed')} popped {md('smoke')} | fire {np.median([o['ft'] for o in q]):.0f} s smoke {np.median([o['st'] for o in q]):.0f} s | {' '.join(ids[:6])}",flush=True)
