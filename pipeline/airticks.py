import polars as pl,json,collections
D=json.load(open('data/site2.frozen.json')); out={}
for m,M in D.items():
    t=pl.scan_parquet(f'data/throws_by_map/{m}.parquet'); w=pl.DataFrame([dict(id=l['id'],key=l['key'],rn=int(l['rn']),steamid=str(l['steamid']),type=l['type'],yaw_=l['yaw'],pitch_=l['pitch']) for l in M['lineups']])
    r=w.lazy().join(t,on=['key','rn','steamid','type']).filter(((pl.col('yaw')-pl.col('yaw_')).abs()<.02)&((pl.col('pitch')-pl.col('pitch_')).abs()<.02)).select('id','airticks','x0','y0','z0','rel_speed','rel_vz','v0').collect()
    for x in r.iter_rows(named=True): out[x.pop('id')]=x
json.dump(out,open('data/capture/release.json','w')); print(len(out),'of',sum(len(M['lineups']) for M in D.values()))
A=[(('stand' if l['move']=='stand' else 'move'),out[l['id']]['airticks']) for M in D.values() for l in M['lineups'] if l['jump'] and l['id'] in out]
for k in('stand','move'): print(k,sorted(collections.Counter(a for b,a in A if b==k).items()))
