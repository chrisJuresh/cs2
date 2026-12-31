"""Join the lineup library with first-contact positions and count how often each lineup is really thrown.
Usage (from F:/cs2-data): python code/site.py  ->  data/site2.json (numbers and geometry) and data/areas/<map>.json (places that need a name)"""
import sys; sys.path.insert(0,'code')
from common import *
from scipy.spatial import cKDTree
import json, re, os
RAD={'smoke':130,'molotov':140,'flash':230,'he':190}
THIN={'de_overpass','de_train','de_vertigo','de_cache'}      # few demos in the raw archives, so three pros are enough there
LIB=json.load(open('data/library.json')); POS=json.load(open('data/positions2.json')); A=pl.read_parquet('data/assign2.parquet'); R=rounds()
U=pl.read_parquet(C+'utility.parquet').join(R.select('map_uid','real_round','winner_side','map_name','ct_team'),on=['map_uid','real_round']).join(pl.read_parquet(C+'round_slots.parquet').select('map_uid','real_round','steamid','side'),on=['map_uid','real_round','steamid']).drop_nulls(['x','y','z','x0','y0'])
NR={k:v for k,v in R.group_by('map_name').agg(pl.struct('map_uid','real_round').n_unique()).iter_rows()}
def areas(P,r):
    """greedy groups of nearby points; returns label per point and the group centres, biggest first"""
    X=np.array(P)*[1,1,1.3]; t=cKDTree(X); nb=t.query_ball_point(X,r); free=np.ones(len(X),bool); lab=-np.ones(len(X),int); cen=[]
    while free.any():
        c=[sum(free[a] for a in b) if free[i] else 0 for i,b in enumerate(nb)]; i=int(np.argmax(c)); b=[a for a in nb[i] if free[a]]; lab[b]=len(cen); free[b]=False; cen.append(np.median(np.array(P)[b],axis=0).round().tolist())
    return lab.tolist(),cen
site={}; os.makedirs('data/areas',exist_ok=True)
for m in sorted(LIB):
    t=open(f'vrf/out/resource/overviews/{m}.txt').read(); g=lambda k:float(re.search(rf'"{k}"\s+"(-?[\d.]+)"',t)[1]); low=re.search(r'"lower".*?"AltitudeMax"\s+"(-?[\d.]+)"',t,re.S)
    mn=3 if m in THIN else 5; L=[l for l in LIB[m] if l['players']>=mn or (l['spawn'] and l['players']>=3)]
    r=R.filter(pl.col('map_name')==m); ev=r.select('ev','event_name').unique().sort('ev'); sides={}
    for sd in('ct','t'):
        u=U.filter((pl.col('map_name')==m)&(pl.col('side')==sd)); base=(r['winner_side']==sd).mean(); ps=POS.get(f'{m}|{sd}',{'pos':[],'rounds':0,'base':base,'demos':0})
        a=A.filter((pl.col('map_name')==m)&(pl.col('side')==sd)); link={}
        for ty in RAD:
            q=[l for l in L if l['side']==sd and l['type']==ty]; v=u.filter(pl.col('type')==ty)
            if not q or not v.height: continue
            # a throw counts for the nearest shown lineup, judged by where it was thrown from and where it landed
            V=np.c_[v.select('x0','y0').to_numpy()/70,v.select('x','y').to_numpy()/RAD[ty],v['z'].to_numpy()/RAD[ty]*.8].astype(float)
            K=np.array([[*(np.array((l['stand'])[:2])/70),l['land'][0]/RAD[ty],l['land'][1]/RAD[ty],l['land'][2]/RAD[ty]*.8] for l in q]); d,i=cKDTree(K).query(V); ok=d<1.15
            v=v.with_columns(li=pl.Series(np.where(ok,i,-1))).filter(pl.col('li')>=0).unique(['map_uid','real_round','li'])
            for li,x in v.group_by('li'):
                l=q[li[0]]; n=x.height; w=(x['winner_side']==sd).mean(); l.update(uses=n,share=n/NR[m],win=w,lift=w-base,ci=1.96*np.sqrt(base*(1-base)/n))
            z=v.join(a.select('map_uid','real_round','steamid','c'),on=['map_uid','real_round','steamid'])
            for (c,li),x in z.group_by(['c','li']): link.setdefault(c,{})[id(q[li])]=x.height
        for p in ps['pos']: p['_l']=link.get(p['c'],{})
        sides[sd]=dict(rounds=ps['rounds'],demos=ps['demos'],base=ps['base'],pos=ps['pos'])
    L=[l for l in L if l.get('uses',0)>=8 or l['spawn']]; L.sort(key=lambda l:(l['side'],-l.get('share',0)))
    for i,l in enumerate(L): l['id']=f"{m[3:]}-{l['side']}-{l['type'][0]}{i:03d}"; l.setdefault('uses',0); l.setdefault('share',0)
    for sd in sides:
        for p in sides[sd]['pos']:
            z=p.pop('_l'); p['lineups']=[{'id':l['id'],'n':z[id(l)],'share':z[id(l)]/p['n_player']} for l in sorted(L,key=lambda l:-z.get(id(l),0)) if z.get(id(l),0)>=3][:16]
    T,TC=areas([l['land'] for l in L],170); O,OC=areas([(l['runup'] or l['stand']) for l in L],130)
    for l,a_,b_ in zip(L,T,O): l['target']=a_; l['origin']=b_
    site[m]=dict(ov=dict(x=g('pos_x'),y=g('pos_y'),s=g('scale'),low=float(low[1]) if low else None),games=r['map_uid'].n_unique(),rounds=NR[m],events=ev.height,first=ev['event_name'][0],last=ev['event_name'][-1],sides=sides,lineups=L,targets=TC,origins=OC)
    json.dump(dict(targets=TC,origins=OC),open(f'data/areas/{m[3:]}.json','w'))
    print(m,'lineups',len(L),'targets',len(TC),'origins',len(OC),'positions',len(sides['ct']['pos']),len(sides['t']['pos']),'top',[(l['id'],round(l['share'],2),l['players']) for l in sorted(L,key=lambda l:-l['share'])[:3]],flush=True)
json.dump(site,open('data/site2.json','w'))
