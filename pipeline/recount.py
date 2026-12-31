"""Final lineup numbers. Drops lineups that land on the same spot as a better one from the same position, then counts, per position,
the rounds where a player who started there threw that grenade type and it landed at that spot (nearest shown spot, within the type's radius, by 75 s)."""
import sys; sys.path.insert(0,'code')
from common import *
import json
RAD={'smoke':130,'molotov':140,'flash':230,'he':190}
S=json.load(open('data/site.json')); A=pl.read_parquet('data/assign.parquet'); R=rounds()
U=pl.read_parquet(C+'utility.parquet').filter(pl.col('t_throw')<=75).join(A.select('map_uid','real_round','steamid','side','map_name','c'),on=['map_uid','real_round','steamid']).join(R.select('map_uid','real_round','winner_side'),on=['map_uid','real_round']).drop_nulls(['x','y','z'])
drop=0; ds=[]
for mk,M in S['maps'].items():
    by={l['id']:l for l in M['lineups']}
    for sd in('ct','t'):
        for p in M['sides'][sd]['pos']:
            keep=[]
            for q in sorted(p['lineups'],key=lambda q:-q['share']):
                a=by[q['id']]
                if any(by[k['id']]['type']==a['type'] and np.linalg.norm(np.subtract(by[k['id']]['land'],a['land']))<RAD[a['type']]*.75 for k in keep): drop+=1; continue
                keep.append(q)
            g=U.filter((pl.col('map_name')==mk)&(pl.col('side')==sd)&(pl.col('c')==p['c'])); base=p['win']
            for ty in RAD:
                qs=[q for q in keep if by[q['id']]['type']==ty]; h=g.filter(pl.col('type')==ty)
                if not qs: continue
                X=h.select('x','y','z').to_numpy().astype(float); D=np.stack([np.linalg.norm((X-by[q['id']]['land'])*[1,1,.8],axis=1) for q in qs]); near=D.argmin(0); ok=D.min(0)<RAD[ty]
                for i,q in enumerate(qs):
                    m=h.filter(pl.Series(ok&(near==i))); r=m.unique(['map_uid','real_round']); n=r.height
                    if n==0: q['uses']=0; continue
                    w=(r['winner_side']==sd).mean(); se=np.sqrt(base*(1-base)/n); old=q['share']
                    q.update(uses=n,share=n/p['n'],win=w,lift=w-base,ci=1.96*se,t=float(m['t_throw'].median()),t25=float(m['t_throw'].quantile(.25)),t75=float(m['t_throw'].quantile(.75)),_a=(w-base)*.02**2/(.02**2+se**2)); ds.append(q['share']-old)
            z=[q['id'] for q in keep if q['uses']<6]; 
            if z: print('too few throws, dropped',mk,sd,z)
            keep=[q for q in keep if q['uses']>=6]; mx=max(q['share'] for q in keep)
            for q in keep:
                l=by[q['id']]; q['score']=round(100*(.5*(q['share']/mx)**.5+.25*np.clip(.5+q.pop('_a')/.05,0,1)+.25*min(1,l['players']/6)*(1 if l['move']=='stand' else .6)))
            p['lineups']=sorted(keep,key=lambda q:-q['score'])
json.dump(S,open('data/site_final.json','w')); print('dropped',drop,'entries',len(ds),'share change median %.4f p5 %.3f p95 %.3f'%(np.median(ds),*np.quantile(ds,[.05,.95])),'max share',max(q['share'] for M in S['maps'].values() for s in M['sides'].values() for p in s['pos'] for q in p['lineups']))
