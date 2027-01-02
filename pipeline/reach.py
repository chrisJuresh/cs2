"""Which lineups come down where no player can be reached: counts how often players stood near each landing, from every recorded position. Usage (from F:/cs2-data): python code/reach.py <map>  ->  check/reach_<map>.json"""
import sys,json,os,numpy as np,polars as pl
from scipy.spatial import cKDTree
O=os.environ.get('OUT','check'); m=sys.argv[1]; P=pl.scan_parquet('data/clean/positions.parquet').filter((pl.col('map_name')=='de_'+m)&pl.col('alive')&(pl.col('t')>=0)).select('X','Y','Z').collect().to_numpy().astype(float)
T=cKDTree(P[:,:2]); D=json.load(open(f'{O}/drop_{m}.json')) if os.path.exists(f'{O}/drop_{m}.json') else {}; out={}
for l in json.load(open(os.environ.get('SITE3','data/site3.json')))['de_'+m]['lineups']:
    x,y,z=l['land']; k=l['type']; d=D.get(l['id'],[0])[0]; f=z-(d if k=='molotov' and d<300 else 0)            # a fire drops to the floor below its burst
    r,lo,hi=dict(molotov=(170,-90,60),smoke=(190,-170,110),he=(300,-300,200),flash=(1200,-900,400))[k]          # how far it reaches, and how far below and above its spot feet may be
    q=P[T.query_ball_point((x,y),r)]; n=int(((q[:,2]-f>=lo)&(q[:,2]-f<=hi)).sum()) if len(q) else 0; out[l['id']]=[n,len(q),round(f)]
json.dump(out,open(f'{O}/reach_{m}.json','w')); print(m,len(P),'positions; lineups with under 20 nearby:',sorted((v[0],i,v[1],v[2]) for i,v in out.items() if v[0]<20))
