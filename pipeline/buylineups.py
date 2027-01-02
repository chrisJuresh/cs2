"""Counts per buy for the spawn versions and the rare molotovs that stop smokes, from their own throws. buys.py counts every throw for the nearest lineup, which mixes up
versions that leave the hand in nearly the same place from different spawns. Everything else keeps its count.
Usage (from F:/cs2-data): python code/buylineups.py   ->  data/buys.json (reads next/new_ids.txt and data/spawnruns)"""
import sys; sys.path.insert(0,'code')
import json,os,glob,math,polars as pl,buys as B
from common import C,rounds
Y=json.load(open('data/buys.json')); S=json.load(open('data/site3.json')); T={l['id']:l for M in S.values() for l in M['lineups']}; plan={p['id']:p for p in json.load(open('next/spawn/plan.json'))}; R=[r for f in glob.glob('data/spawnruns/*.json') for r in json.load(open(f)) if r['off']<=12 and r['dev']<=8 and r['turn']<=4]
cls=B.classes(rounds()).filter(pl.col('buy').is_not_null()).select('map_uid','map_name','real_round','side','buy','winner_side'); ids=[i for i in open('next/new_ids.txt').read().split() if i not in Y[T[i]['map']]['lineups']]; maps={T[i]['map'] for i in ids}
U=pl.scan_parquet(C+'utility.parquet').drop_nulls(['x','y','z','x0','y0']).filter(pl.any_horizontal([pl.col('map_uid').str.ends_with(m) for m in maps])).select('map_uid','real_round','type','steamid','x0','y0','x','y','z','t_throw').collect()
for i in ids:
    l=T[i]; m=l['map']; base=cls.filter((pl.col('map_name')==m)&(pl.col('side')==l['side'])); u=U.filter(pl.col('map_uid').str.ends_with(m)&(pl.col('type')==l['type']))
    if i in plan:
        g=[r for r in R if r['map']==m and r['side']==l['side'] and r['type']==l['type'] and r['spawn']==l['spawn'] and math.dist((r['x'],r['y'],r['z']),plan[i]['land'])<200]; q=pl.DataFrame([(r['key'].split('/')[0]+'_'+m,str(r['steamid']),float(r['x']),float(r['y'])) for r in g],schema=['map_uid','steamid','gx','gy'],orient='row')
        v=u.with_columns(pl.col('steamid').cast(pl.String)).join(q,on=['map_uid','steamid']).filter(((pl.col('x')-pl.col('gx'))**2+(pl.col('y')-pl.col('gy'))**2).sqrt()<3)
    else: g=None; v=u.filter((((pl.col('x0')-l['stand'][0])**2+(pl.col('y0')-l['stand'][1])**2).sqrt()<60)&(((pl.col('x')-l['land'][0])**2+(pl.col('y')-l['land'][1])**2+(pl.col('z')-l['land'][2])**2).sqrt()<160))
    v=v.join(base,on=['map_uid','real_round']).unique(['map_uid','real_round']); o={}
    for (b,),x in v.group_by(['buy']):
        p=base.filter(pl.col('buy')==b).select((pl.col('winner_side')==l['side']).mean()).item(); o[b]=[x.height,round((x['winner_side']==l['side']).mean(),3),round(1.96*math.sqrt(p*(1-p)/x.height),3)]
    Y[m]['lineups'][i]=o; print(i,'throws',l['uses'],'runs',g and len(g),'counted',o,flush=True)
json.dump(Y,open('data/buys.json.new','w')); os.replace('data/buys.json.new','data/buys.json')
