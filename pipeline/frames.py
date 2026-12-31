"""Raw match archives to compact player tracks: 8 samples a second for the first 75 seconds of every round.
Usage (from F:/cs2-data): python code/frames.py <tar>   ->  data/frames/<tar>.parquet and data/smokes/<tar>.parquet"""
import polars as pl, tarfile, io, re, sys, os
from concurrent.futures import ProcessPoolExecutor
from collections import deque
STEP=8; LEN=75*64
def one(a):
    key,tb,rb,sb=a
    try:
        fr=pl.read_parquet(io.BytesIO(rb)).select(rn=pl.col('round_num').cast(pl.Int32),fz=pl.col('freeze_end').cast(pl.Int32)).drop_nulls()
        t=pl.read_parquet(io.BytesIO(tb),columns=['tick','steamid','X','Y','Z','pitch','yaw','side','health','round_num'])
        t=t.rename({'round_num':'rn'}).with_columns(pl.col('rn').cast(pl.Int32)).join(fr,on='rn').with_columns(d=pl.col('tick')-pl.col('fz'))
        t=t.filter(pl.col('d').is_between(0,LEN)&(pl.col('d')%STEP==0)).select(key=pl.lit(key),rn='rn',f=(pl.col('d')//STEP).cast(pl.Int16),steamid=pl.col('steamid').cast(pl.String),
            ct=pl.col('side')=='ct',hp=pl.col('health').fill_null(0).cast(pl.Int16),X=pl.col('X'),Y=pl.col('Y'),Z=pl.col('Z'),pitch=pl.col('pitch'),yaw=pl.col('yaw')).unique(['rn','f','steamid'])
        s=pl.read_parquet(io.BytesIO(sb)).select(key=pl.lit(key),rn=pl.col('round_num').cast(pl.Int32),a=pl.col('start_tick').cast(pl.Float64),b=pl.col('end_tick').cast(pl.Float64),X=pl.col('X').cast(pl.Float32),Y=pl.col('Y').cast(pl.Float32),Z=pl.col('Z').cast(pl.Float32)).join(fr,on='rn')
        s=s.with_columns(a=(pl.col('a')-pl.col('fz'))/STEP,b=(pl.col('b').fill_null(1e9)-pl.col('fz'))/STEP).drop('fz')
        return key,t,s,None
    except Exception as e: return key,None,None,repr(e)
def items(tar):
    cur=None;buf={}
    with tarfile.open(tar,'r|') as tf:
        for m in tf:
            g=re.search(r'/(\d{6,})/(m\d+(?:_p\d+)?_de_\w+|m\d+_de_\w+)/(ticks|rounds|smokes)\.parquet$',m.name)
            if not g: continue
            k=f'{g[1]}/{g[2]}'
            if k!=cur: cur,buf=k,{}
            buf[g[3]]=tf.extractfile(m).read()
            if len(buf)==3: yield k,buf['ticks'],buf['rounds'],buf['smokes']; buf={}
if __name__=='__main__':
    tar=sys.argv[1]; b=os.path.basename(tar)[:-4]; T=[];S=[];err=0
    os.makedirs('data/frames',exist_ok=True); os.makedirs('data/smokes',exist_ok=True)
    with ProcessPoolExecutor(int(os.environ.get('NW','3'))) as ex:
        q=deque()
        def drain():
            global err
            k,t,s,e=q.popleft().result()
            if e: err+=1; print('ERR',k,e,flush=True)
            else: T.append(t); S.append(s)
        for it in items(tar):
            q.append(ex.submit(one,it))
            if len(q)>4: drain()
        while q: drain()
    d=pl.concat(T).sort('key','rn','f'); d.write_parquet(f'data/frames/{b}.parquet'); pl.concat(S,how='vertical_relaxed').write_parquet(f'data/smokes/{b}.parquet')
    print(b,'demos',len(T),'rows',d.height,'errors',err,flush=True)
