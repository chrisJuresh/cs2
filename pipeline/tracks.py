"""Everyone's place twice a second for the whole round, up to 115 seconds, for links.py. frames.py is finer but stops at 75 seconds, before most bomb plants.
Usage (from F:/cs2-data): python code/tracks.py <tar>...   ->  data/tracks/<tar>.parquet"""
import sys; sys.path.insert(0,'code')
import polars as pl, io, os
from concurrent.futures import ProcessPoolExecutor
from collections import deque
from frames import items
STEP,LEN=32,115*64
def one(a):
    key,tb,rb,_=a
    try:
        fr=pl.read_parquet(io.BytesIO(rb)).select(rn=pl.col('round_num').cast(pl.Int32),fz=pl.col('freeze_end').cast(pl.Int32)).drop_nulls()
        t=pl.read_parquet(io.BytesIO(tb),columns=['tick','steamid','X','Y','Z','health','round_num']).rename({'round_num':'rn'}).with_columns(pl.col('rn').cast(pl.Int32)).join(fr,on='rn').with_columns(d=pl.col('tick')-pl.col('fz'))
        return key,t.filter(pl.col('d').is_between(0,LEN)&(pl.col('d')%STEP==0)).select(key=pl.lit(key),rn='rn',f=(pl.col('d')//STEP).cast(pl.Int16),steamid=pl.col('steamid').cast(pl.String),hp=pl.col('health').fill_null(0).cast(pl.Int16),X=pl.col('X').cast(pl.Float32),Y=pl.col('Y').cast(pl.Float32),Z=pl.col('Z').cast(pl.Float32)).unique(['rn','f','steamid']),None
    except Exception as e: return key,None,repr(e)
if __name__=='__main__':
    os.makedirs('data/tracks',exist_ok=True)
    for tar in sys.argv[1:]:
        b=os.path.basename(tar)[:-4]; T=[]; err=0
        if os.path.exists(f'data/tracks/{b}.parquet'): continue
        with ProcessPoolExecutor(int(os.environ.get('NW','3'))) as ex:
            q=deque()
            def drain():
                global err
                k,t,e=q.popleft().result()
                if e: err+=1; print('ERR',k,e,flush=True)
                else: T.append(t)
            for it in items(tar):
                q.append(ex.submit(one,it))
                if len(q)>4: drain()
            while q: drain()
        pl.concat(T).sort('key','rn','f','steamid').write_parquet(f'data/tracks/{b}.parquet.part'); os.replace(f'data/tracks/{b}.parquet.part',f'data/tracks/{b}.parquet'); print(b,'demos',len(T),'errors',err,flush=True)
