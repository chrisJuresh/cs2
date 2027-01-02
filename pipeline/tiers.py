"""Do matches from other sources put players in the same places as the top events we already use? Full buys, 20 seconds in.
Usage (from the site folder): python code/tiers.py   after ingest.py; reads data/new/x_*. The yardstick is the same number of our own matches, drawn at random."""
import sys; sys.path.insert(0,'code')
from common import *
C='data/clean/'      # the published set alone is the yardstick
import glob,json,numpy as np
LO=int(sys.argv[1]) if len(sys.argv)>1 else 35
L={}
for o in json.load(open('fetch_list.json')):
    L[o['path']]=o
H={}
for f in glob.glob('/trim/*/*de_*/header.json'): h=json.load(open(f)); k='/'.join(f.split('/')[-3:-1]); H[k]=('PGL Bucharest 2026' if h['event']=='PGL Bucharest 2026' else 'other top' if h['src'].startswith('skk') else '2025 lower' if h['src'].startswith('ald') else 'a ranked team' if (h['stars'] or 0)>0 else 'no ranked team')
N=lambda n:pl.concat([pl.read_parquet(f) for f in glob.glob(f'data/new/x_*/{n}.parquet')],how='diagonal_relaxed')
mp=N('maps').filter('ok').with_columns(tier=pl.col('key').replace_strict(H,default=None)).unique('map_uid'); print(mp.group_by('tier').len().rows(),'not ok',N('maps').filter(~pl.col('ok')).group_by('why').len().rows())
R=full(N('rounds')).join(mp.select('map_uid','map_name','tier'),on='map_uid'); P=N('positions').filter((pl.col('t')==20)&pl.col('alive')).select('map_uid','real_round','side','X','Y','Z').join(R.select('map_uid','real_round','map_name','tier','winner_side'),on=['map_uid','real_round'])
M=pl.read_parquet(C+'maps.parquet').select('map_uid','map_name',ev=pl.col('event_id').str.slice(1).cast(int)).filter(pl.col('ev')>=LO); O=full(pl.read_parquet(C+'rounds.parquet')).join(M,on='map_uid')
Q=pl.scan_parquet(C+'positions.parquet').filter((pl.col('t')==20)&pl.col('alive')).select('map_uid','real_round','side','X','Y','Z').join(O.lazy().select('map_uid','real_round','map_name'),on=['map_uid','real_round']).collect()
c=((pl.col('X')//250).cast(pl.Int32)*1000+(pl.col('Y')//250).cast(pl.Int32)*10+(pl.col('Z')//200).cast(pl.Int32)%10).alias('c'); P=P.with_columns(c); Q=Q.with_columns(c)
def diff(a,b): j=a.group_by('c').len().with_columns(pl.col('len')/a.height).join(b.group_by('c').len().with_columns(pl.col('len')/b.height),on='c',how='full',coalesce=True).fill_null(0); return float((j['len']-j['len_right']).abs().sum()/2)
rng=np.random.default_rng(1); A={}
for m in sorted(P['map_name'].unique()):
    for s in('ct','t'):
        q=Q.filter((pl.col('map_name')==m)&(pl.col('side')==s)); 
        if not q.height: continue
        g=q['map_uid'].unique().to_list()
        for t in sorted(P['tier'].drop_nulls().unique()):
            p=P.filter((pl.col('map_name')==m)&(pl.col('side')==s)&(pl.col('tier')==t)); n=p['map_uid'].n_unique()
            if n<6: continue
            ch=[]
            for _ in range(12): k=set(rng.choice(g,min(n,len(g)//2),replace=False)); ch.append(diff(q.filter(pl.col('map_uid').is_in(k)),q.filter(~pl.col('map_uid').is_in(k))))
            d=diff(p,q); A.setdefault(t,[]).append((d,np.mean(ch),np.std(ch))); print(f'{m[3:]:9s}{s:3s}{t:20s}{n:4d} matches  difference {d:.2f}  chance {np.mean(ch):.2f} (up to {np.max(ch):.2f})')
for t,v in A.items(): v=np.array(v); print(f'ALL {t:20s} difference {v[:,0].mean():.3f} against {v[:,1].mean():.3f} by chance, in {len(v)} maps and sides')
