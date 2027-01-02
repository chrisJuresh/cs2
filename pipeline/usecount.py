"""How often every lineup on the site is thrown, and how those rounds go, on all chosen matches. bybuy.py calls it.
credit.py says which lineup a throw counts for. Each lineup is found by the throw most pros make (site3.json), like in buys.py, and never by the one that was filmed:
that can be one player's own version, and then a common lineup drops to nothing or its total comes out lower than its buys."""
import sys; sys.path.insert(0,'code')
from common import *
from credit import RAD, credit, throws
import json
SHAPE=('stand','pitch','yaw','jump','crouch','btn','land')
def recount(maps):
    R=rounds(); TYPICAL={l['id']:{k:l[k] for k in SHAPE} for M in json.load(open('data/site3.json')).values() for l in M['lineups']}
    for m,M in maps.items():
        r=R.filter(pl.col('map_name')==m).unique(['map_uid','real_round']); ev=r.filter(pl.col('event_name')!='other match').group_by('event_name').agg(pl.col('ev').min(),a=pl.col('match_id').cast(pl.Int64).min(),b=pl.col('match_id').cast(pl.Int64).max()); M.update(games=r['map_uid'].n_unique(),rounds=r.height,events=ev.height,first=ev.sort('ev','a')['event_name'][0],last=ev.sort('ev','b')['event_name'][-1])      # two events can share a number, and then the later match decides
        U=throws(m).join(r.select('map_uid','real_round','winner_side'),on=['map_uid','real_round'])
        for sd in('ct','t'):
            base=(r['winner_side']==sd).mean()
            for ty in RAD:
                q=[l for l in M['lineups'] if l['side']==sd and l['type']==ty]; v=U.filter((pl.col('side')==sd)&(pl.col('type')==ty))
                if not q or not v.height: continue
                v=v.with_columns(li=pl.Series(credit(v,[{**l,**TYPICAL.get(l['id'],{})} for l in q],ty))).filter(pl.col('li')>=0).unique(['map_uid','real_round','li']); got={k:(n,w) for k,n,w in v.group_by('li').agg(pl.len(),(pl.col('winner_side')==sd).mean().alias('w')).iter_rows()}
                for k,l in enumerate(q):
                    n,w=got.get(k,(0,base)); l.update(uses=n,share=n/r.height,win=w,lift=w-base,ci=float(1.96*np.sqrt(base*(1-base)/max(n,1))))
