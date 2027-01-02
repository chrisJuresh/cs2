"""How often every lineup on the site is thrown, and how those rounds go, on all chosen matches. bybuy.py calls it.
A throw counts for the nearest lineup, judged by where it was thrown from and where it landed, as in site.py."""
import sys; sys.path.insert(0,'code')
from common import *
from scipy.spatial import cKDTree
RAD={'smoke':130,'molotov':140,'flash':230,'he':190}
def recount(maps):
    R=rounds(); U=pl.read_parquet(C+'utility.parquet').join(R.select('map_uid','real_round','winner_side','map_name'),on=['map_uid','real_round']).join(pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','steamid','side'),on=['map_uid','real_round','steamid']).drop_nulls(['x','y','z','x0','y0'])
    for m,M in maps.items():
        r=R.filter(pl.col('map_name')==m).unique(['map_uid','real_round']); ev=r.select('ev','event_name').unique().sort('ev'); M.update(games=r['map_uid'].n_unique(),rounds=r.height,events=ev['event_name'].n_unique(),first=ev['event_name'][0],last=ev['event_name'][-1])
        for sd in('ct','t'):
            base=(r['winner_side']==sd).mean()
            for ty,rad in RAD.items():
                q=[l for l in M['lineups'] if l['side']==sd and l['type']==ty]; v=U.filter((pl.col('map_name')==m)&(pl.col('side')==sd)&(pl.col('type')==ty))
                if not q or not v.height: continue
                K=np.array([[l['stand'][0]/70,l['stand'][1]/70,l['land'][0]/rad,l['land'][1]/rad,l['land'][2]/rad*.8] for l in q]); d,i=cKDTree(K).query(np.c_[v.select('x0','y0').to_numpy()/70,v.select('x','y').to_numpy()/rad,v['z'].to_numpy()/rad*.8].astype(float))
                v=v.with_columns(li=pl.Series(np.where(d<1.15,i,-1))).filter(pl.col('li')>=0).unique(['map_uid','real_round','li']); got={k:(n,w) for k,n,w in v.group_by('li').agg(pl.len(),(pl.col('winner_side')==sd).mean().alias('w')).iter_rows()}
                for k,l in enumerate(q):
                    n,w=got.get(k,(0,base)); l.update(uses=n,share=n/r.height,win=w,lift=w-base,ci=float(1.96*np.sqrt(base*(1-base)/max(n,1))))
