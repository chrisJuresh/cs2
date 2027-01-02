"""How often every lineup on the site is thrown, and how those rounds go, on all chosen matches. bybuy.py calls it.
credit.py says which lineup a throw counts for."""
import sys; sys.path.insert(0,'code')
from common import *
from credit import RAD, credit, throws
def recount(maps):
    R=rounds()
    for m,M in maps.items():
        r=R.filter(pl.col('map_name')==m).unique(['map_uid','real_round']); ev=r.select('ev','event_name').unique().sort('ev'); M.update(games=r['map_uid'].n_unique(),rounds=r.height,events=ev['event_name'].n_unique(),first=ev['event_name'][0],last=ev['event_name'][-1])
        U=throws(m).join(r.select('map_uid','real_round','winner_side'),on=['map_uid','real_round'])
        for sd in('ct','t'):
            base=(r['winner_side']==sd).mean()
            for ty in RAD:
                q=[l for l in M['lineups'] if l['side']==sd and l['type']==ty]; v=U.filter((pl.col('side')==sd)&(pl.col('type')==ty))
                if not q or not v.height: continue
                v=v.with_columns(li=pl.Series(credit(v,q,ty))).filter(pl.col('li')>=0).unique(['map_uid','real_round','li']); got={k:(n,w) for k,n,w in v.group_by('li').agg(pl.len(),(pl.col('winner_side')==sd).mean().alias('w')).iter_rows()}
                for k,l in enumerate(q):
                    n,w=got.get(k,(0,base)); l.update(uses=n,share=n/r.height,win=w,lift=w-base,ci=float(1.96*np.sqrt(base*(1-base)/max(n,1))))
