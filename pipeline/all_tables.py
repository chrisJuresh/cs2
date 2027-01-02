"""The published clean tables plus every new match that ingest.py read, as one set: data/all/*.parquet, which common.py uses.
Usage (from the site folder): python code/all_tables.py [folder with trimmed demos, for their headers]
A new match gets the season number of the newest top event played on the same or an earlier game version, so the season limits in common.py work for it too.
Left out: matches the published set already has (same match number, or the same ten players, map and score on a game version within 3 of it), second copies among the new ones, games where the players changed, and games under 13 rounds."""
import sys; sys.path.insert(0,'code')
import polars as pl, glob, json, os, re, collections
TR=sys.argv[1] if len(sys.argv)>1 else '/trim'; C='data/clean/'; O='data/all/'; os.makedirs(O,exist_ok=True)
M=pl.read_parquet(C+'maps.parquet'); FS=[f for f in sorted(glob.glob('data/new/x_*')) if os.path.exists(f+'/maps.parquet')]
rd=lambda n:pl.concat([pl.read_parquet(f'{f}/{n}.parquet') for f in FS],how='diagonal_relaxed')
H={}
for f in glob.glob(f'{TR}/*/*de_*/header.json'): H['/'.join(f.replace(os.sep,'/').split('/')[-3:-1])]=json.load(open(f))
N=rd('maps').unique('key',keep='last',maintain_order=True).sort('key'); why=collections.Counter(); ev=sorted((int(p),int(e[1:])) for p,e in M.select('patch','event_id').iter_rows() if p and p.isdigit())
def season(p): q=[e for v,e in ev if v<=p]; return max(q) if q else 0
TOP=('PGL Bucharest 2026','PGL Major Singapore 2026')
def good(h): return h.get('event') in TOP or float(h.get('stars') or 0)>0 or (h.get('src') or '').startswith('skk')      # a top event, or a match with a ranked team. The rest stand in other places more often than chance explains (tiers.py)
def who(a,b): return frozenset((a+','+b).split(','))
old=collections.defaultdict(list)
for a,b,mp,s1,s2,p in M.select('roster1','roster2','map_name','score1','score2','patch').iter_rows():
    if a and b: old[(who(a,b),mp)].append((sorted((s1 or 0,s2 or 0)),int(p) if p and p.isdigit() else 0))
have=set(M['map_uid']); G=collections.OrderedDict()
for r in N.iter_rows(named=True): G.setdefault(r['map_uid'],[]).append(r)
rows=[]; seen={}; prints=set(); keep=[]
for uid,ps in G.items():
    h=[H.get(p['key'],{}) for p in ps]; patch=int(h[0].get('header',{}).get('patch_version') or 0); n=sum(p['n_rounds_real'] for p in ps)
    if uid in have: why['already had']+=1; continue
    if not good(h[0]): why['no ranked team']+=1; continue
    if any(p['why']=='players changed' for p in ps) or len({who(p['roster1'],p['roster2']) for p in ps})>1: why['players changed']+=1; continue
    s=[sum(p['score1'] if p['roster1']==ps[0]['roster1'] else p['score2'] for p in ps)]; s.append(n-s[0]); w=who(ps[0]['roster1'],ps[0]['roster2']); mp=ps[0]['map_name']
    if n<13: why['under 13 rounds']+=1; continue
    pr=tuple(x.get('print') for x in h)
    if pr in prints or any(abs(patch-v)<=3 and max(abs(a-b) for a,b in zip(sorted(s),t))<=1 for t,v in old.get((w,mp),[])): why['same game again']+=1; continue
    prints.add(pr); old[(w,mp)].append((sorted(s),patch)); keep.append(uid); e=season(patch)
    rows.append(dict(map_uid=uid,match_id=ps[0]['match_id'],map_name=mp,event_id=f'E{e}',event_name=h[0].get('event') or 'other match',patch=str(patch),dataset=(h[0].get('src') or '').split('/')[0],n_parts=len(ps),n_rounds_real=n,score1=s[0],score2=s[1],roster1=ps[0]['roster1'],roster2=ps[0]['roster2'],legal=True,stars=h[0].get('stars')))
K=pl.DataFrame({'map_uid':keep}); new=pl.DataFrame(rows,infer_schema_length=None)
pl.concat([M,new],how='diagonal_relaxed').write_parquet(O+'maps.parquet')
for n in('rounds','round_slots','events','positions'):
    d=rd(n).join(K,on='map_uid',how='semi').unique(maintain_order=False) if n!='positions' else rd(n).join(K,on='map_uid',how='semi').unique(['map_uid','real_round','steamid','t'])
    if n=='rounds': d=d.unique(['map_uid','real_round'],keep='first'); R=d
    o=pl.read_parquet(f'{C}{n}.parquet'); d=d.select([pl.col(c).cast(o.schema[c]) for c in d.columns if c in o.columns]); pl.concat([o,d],how='diagonal_relaxed').write_parquet(f'{O}{n}.parquet'); print(n,o.height,'+',d.height)
T=pl.concat([pl.read_parquet(f'data/throws_{os.path.basename(f)}.parquet',columns=['key','rn','type','steamid','t','fly','x0','y0','x','y','z']) for f in FS],how='vertical_relaxed').unique(['key','rn','type','steamid','t'])
T=T.join(R.select('map_uid','real_round',key='part_path',rn='part_round_num'),on=['key','rn']).select('map_uid','real_round','type',steamid=pl.col('steamid').cast(pl.String),t_throw=pl.col('t').cast(pl.Float32),t_start=(pl.col('t')+pl.col('fly')).cast(pl.Float32),x0=pl.col('x0').cast(pl.Float32),y0=pl.col('y0').cast(pl.Float32),x=pl.col('x').cast(pl.Float32),y=pl.col('y').cast(pl.Float32),z=pl.col('z').cast(pl.Float32)).filter(pl.col('t_throw')>=0)
o=pl.scan_parquet(C+'utility.parquet').collect(); print('utility',o.height,'+',T.height); pl.concat([o,T],how='diagonal_relaxed').write_parquet(O+'utility.parquet')
for n in('place_centers','players'): pl.read_parquet(f'{C}{n}.parquet').write_parquet(f'{O}{n}.parquet')
print('new matches kept',len(keep),'left out',dict(why)); print(new.group_by('map_name','event_id').len().sort('map_name','event_id').group_by('map_name',maintain_order=True).agg(pl.format('{}:{}','event_id','len')).rows())
