"""Lineups that copy an untypical throw: compares the landing we show with every recorded throw from the same spot to the same place. Usage (from F:/cs2-data): python code/oddone.py <site3.json>"""
import sys,json,math,polars as pl
m=pl.scan_parquet('data/clean/maps.parquet').select('map_uid','map_name')
U=pl.scan_parquet('data/clean/utility.parquet').join(m,on='map_uid').select('map_name','type','x0','y0','x','y','z').collect()
K=lambda t:'molotov' if any(s in t for s in('mol','inc','fire')) else 'smoke' if 'smoke' in t else 'flash' if 'flash' in t else 'he'
U=U.with_columns(k=pl.col('type').str.to_lowercase().replace_strict({t.lower():K(t.lower()) for t in U['type'].unique()})); B={k:g for k,g in U.group_by('map_name','k')}; R=[]; none=[]
for mp,M in json.load(open(sys.argv[1])).items():
    for l in M['lineups']:
        L,S=l['land'],l['stand']; g=B.get((mp,l['type']))
        w=g.filter(((pl.col('x0')-S[0]).abs()<90)&((pl.col('y0')-S[1]).abs()<90)&(((pl.col('x')-L[0])**2+(pl.col('y')-L[1])**2)<150**2)) if g is not None else []
        if len(w)<4: none.append(l['id']); continue
        zs=w['z']; near=((zs-L[2]).abs()<40).mean() if l['type']!='molotov' else ((zs<=L[2]+6)&(zs>L[2]-140)).mean()
        R.append((round(near,2),l['id'],'ours',round(L[2]),'typical',round(zs.median()),'off by',round(math.hypot(w['x'].median()-L[0],w['y'].median()-L[1])),'throws',len(w),'uses',l['uses']))
R.sort(); print(len(R),'compared,',len(none),'with too few to compare'); print('landing height differs from most throws:'); [print(' ',*r) for r in R if r[0]<.5]
