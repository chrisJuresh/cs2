"""Flatten the tracks of full-buy 5v5 rounds into one binary file per map for contact.mjs.
With --rest: every other 5v5 round (pistols, ecos, half buys) into data/contact_rest instead.
Layout: rounds x 601 frames x 10 players x 6 floats (x, y, z, pitch, yaw, hp); players 0-4 are CT, 5-9 are T."""
import sys; sys.path.insert(0,'code')
from common import *
import json, glob, os
N=601; REST='--rest' in sys.argv; OUT='data/contact_rest' if REST else 'data/contact'
A=rounds(); A=A.filter((pl.col('ct_n')==5)&(pl.col('t_n')==5)).join(full(A),on=['map_uid','real_round'],how='anti') if REST else full(A)
R=A.with_columns(key=pl.col('part_path').str.extract(r'(\d{6,}/m\d+[^/]*_de_\w+)$')).select('key',pl.col('part_round_num').cast(pl.Int32).alias('rn'),'map_uid','real_round','map_name','winner_side').drop_nulls('key').unique(['key','rn'])
F=sorted(glob.glob('data/frames/*.parquet'))
SM=pl.concat([pl.read_parquet(f) for f in glob.glob('data/smokes/*.parquet')],how='vertical_relaxed')
def prep(m):
    ALL=R.filter(pl.col('map_name')==m); U=sorted(ALL['map_uid'].unique()); COLS=['key','rn','f','steamid','ct','X','Y','Z','pitch','yaw','hp']; meta=[]; bin_=open(f'{OUT}/{m}.bin','wb'); demos=0
    for i in range(0,len(U),100):      # a hundred matches at a time: all of them together take over 13 GB
        r=ALL.filter(pl.col('map_uid').is_in(U[i:i+100])); keys=r['key'].unique().to_list()
        d=pl.concat([pl.scan_parquet(f).select(COLS).filter(pl.col('key').is_in(keys)).join(r.lazy(),on=['key','rn']).collect() for f in F],how='vertical_relaxed')
        # the same demo can sit in two archives
        d=d.unique(['map_uid','real_round','f','steamid']).sort('map_uid','real_round','ct','steamid','f',descending=[False,False,True,False,False]); demos+=d['key'].n_unique()
        s=SM.join(r,on=['key','rn']).unique(['map_uid','real_round','X','Y','a']); SS={k:v for k,v in s.group_by(['map_uid','real_round'])}
        for k,g in d.group_by(['map_uid','real_round'],maintain_order=True):
            ids=g.unique('steamid',maintain_order=True).select('steamid','ct')
            if ids['ct'].sum()!=5 or ids.height!=10: continue
            A=np.zeros((N,10,6),np.float32); f=g['f'].to_numpy(); ix={q:i for i,q in enumerate(ids['steamid'])}; p=np.array([ix[q] for q in g['steamid']])
            A[f,p]=g.select('X','Y','Z','pitch','yaw',pl.col('hp').cast(pl.Float32)).to_numpy()
            q=SS.get(k); sm=[] if q is None else [[round(float(v),1) for v in row] for row in q.select('a','b','X','Y','Z').drop_nulls().iter_rows() if row[0]<N]
            A.tofile(bin_); meta.append(dict(map_uid=k[0],real_round=k[1],key=g['key'][0],rn=g['rn'][0],win=g['winner_side'][0],ids=ids['steamid'].to_list(),smokes=sm))
        del d
    bin_.close(); json.dump(meta,open(f'{OUT}/{m}.json','w')); print(m,'rounds',len(meta),'demos',demos,flush=True)
if __name__=='__main__':
    os.makedirs(OUT,exist_ok=True)
    for m in [a for a in sys.argv[1:] if a!='--rest'] or sorted(ERA): prep(m)
