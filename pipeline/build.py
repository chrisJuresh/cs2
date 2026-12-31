"""Merge near-identical lineups, keep the top positions, write data/site.json (geometry + stats, no prose)."""
import json,sys; sys.path.insert(0,'code')
import numpy as np
from common import *
L=json.load(open('data/lineups.json')); P=json.load(open('data/positions.json'))
OV={}
import re
for m in ERA:
    t=open(f'vrf/out/resource/overviews/{m}.txt').read(); g=lambda k:float(re.search(rf'"{k}"\s+"(-?[\d.]+)"',t)[1])
    low=re.search(r'"lower".*?"AltitudeMax"\s+"(-?[\d.]+)"',t,re.S); OV[m]=dict(x=g('pos_x'),y=g('pos_y'),s=g('scale'),low=float(low[1]) if low else None)
R=rounds(); mp=pl.read_parquet(C+'maps.parquet')
site=dict(maps={})
# direction of kills made from each position (players who started there, killing from within 350u of it)
A=pl.read_parquet('data/assign.parquet'); EV=pl.read_parquet(C+'events.parquet').filter((pl.col('type')=='kill')&~pl.col('post_end')&pl.col('time').is_between(8,70)).select('map_uid','real_round',pl.col('a_slot').alias('slot'),'ax','ay','vx','vy').drop_nulls()
KD=A.join(EV.with_columns(slot=pl.col('slot').cast(A['slot'].dtype)),on=['map_uid','real_round','slot'])
def look(m,side,p):
    k=KD.filter((pl.col('map_name')==m)&(pl.col('side')==side)&(pl.col('c')==p['c'])).filter(((pl.col('ax')-p['x'])**2+(pl.col('ay')-p['y'])**2)<350**2)
    if k.height<8: return None,k.height
    a=np.arctan2((k['vy']-k['ay']).to_numpy(),(k['vx']-k['ax']).to_numpy()); d=np.abs((a[:,None]-a[None]+np.pi)%(2*np.pi)-np.pi); i=(d<.35).sum(1).argmax(); s=a[d[i]<.35]
    return round(float(np.degrees(np.arctan2(np.sin(s).mean(),np.cos(s).mean()))),1),k.height
for m in sorted(ERA):
    r=R.filter(pl.col('map_name')==m); lo,hi=ERA[m]
    ev=r.select('ev','event_name').unique().sort('ev'); sides={}; uniq=[]
    def uid(q):
        for i,u in enumerate(uniq):
            if u['type']==q['type'] and u['side']==q['side'] and np.linalg.norm(np.subtract(u['stand'],q['stand']))<30 and np.linalg.norm(np.subtract(u['land'],q['land']))<110 and u['jump']==q['jump']:
                if q['repeat']>u['repeat']: uniq[i]={**q,'id':u['id']}
                return u['id']
        i=f"{m[3:]}-{q['side']}-{len(uniq):02d}"; uniq.append({**q,'id':i}); return i
    for side in ('ct','t'):
        o=P[f'{m}|{side}']; ps=[]
        for p in o['pos'][:6]:
            ls=[];seen=set()
            for q in L[f"{m}|{side}|{p['c']}"]:
                stat={k:q[k] for k in('uses','share','win','lift','ci','t','t25','t75','score')}
                i=uid({**{k:v for k,v in q.items() if k not in stat and k!='lift_adj'},'side':side})
                if i in seen: continue
                seen.add(i); ls.append({'id':i,**stat})
            yw,nk=look(m,side,p)
            ps.append({'yaw':yw,'kills':nk,**{k:p[k] for k in('c','x','y','z','n','pick','win','lift','ci','kd','surv','op','ok','od','score','place')},'lineups':ls})
        sides[side]=dict(rounds=o['rounds'],base=o['base'],kd=o['kd0'],pos=ps)
    site['maps'][m]=dict(ov=OV[m],games=r['map_uid'].n_unique(),rounds=r.height,events=ev.height,first=ev['event_name'][0],last=ev['event_name'][-1],sides=sides,lineups=uniq)
    print(m,'games',r['map_uid'].n_unique(),'lineups',len(uniq),'per pos',[len(p['lineups']) for s in sides.values() for p in s['pos']])
json.dump(site,open('data/site.json','w'))
