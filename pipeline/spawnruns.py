"""Hold-W throws from spawn, measured and not guessed: for every running throw in a round's first 4.5 seconds, follow the thrower from the moment the round goes live.
It counts when they ran straight from their own spawn with the view still. Usage (from F:/cs2-data): python code/spawnruns.py [tar names]  ->  data/spawnruns/<tar>.json  (rows: map, key, round, side, type, spawn, run, sideways, turn, then the throw)"""
import os; os.environ.setdefault('POLARS_MAX_THREADS','2')
import sys,json,glob,io,re,tarfile,collections,polars as pl,numpy as np
SP={os.path.basename(f)[:-5]:json.load(open(f)) for f in glob.glob('data/spawns/de_*.json')}; os.makedirs('data/spawnruns',exist_ok=True)
K=['key','rn','type','steamid','side','t','fly','pitch','yaw','px','py','pz','ground_speed','jump','airticks','x','y','z']
def run(tar):
    have=pl.read_parquet_schema(f'data/throws_{tar}.parquet'); q=pl.read_parquet(f'data/throws_{tar}.parquet',columns=[k for k in K if k in have]).filter((pl.col('t')<4.5)&(pl.col('ground_speed')>120)).unique(['key','rn','steamid','type','t']); W=collections.defaultdict(list); R=[]
    for r in q.iter_rows(named=True): W[r['key']].append(r)
    left=set(W)
    with tarfile.open(f'data/raw/{tar}.tar') as tf:
        for t in tf:
            n=re.search(r'/(\d{6,})/(m\d+_(de_\w+))/ticks\.parquet$',t.name); k=n and f'{n[1]}/{n[2]}'
            if k not in left: continue
            left.discard(k); m=n[3]; w=W[k]; ids={str(r['steamid']) for r in w}
            if m not in SP: continue
            T=pl.read_parquet(io.BytesIO(tf.extractfile(t).read()),columns=['tick','steamid','round_num','X','Y','yaw']).filter(pl.col('round_num').is_in(list({r['rn'] for r in w}))).with_columns(pl.col('steamid').cast(pl.String)).filter(pl.col('steamid').is_in(list(ids)))
            G={a:g for a,g in T.group_by(['round_num','steamid'])}
            for r in w:
                p=G.get((r['rn'],str(r['steamid'])))
                if p is None or p.height<50: continue
                p=p.unique('tick').sort('tick'); X=p.select('X','Y').to_numpy().astype(float); tk=p['tick'].to_numpy(); mv=np.hypot(*(X-X[0]).T)>4          # nobody can move in freeze time, so the first step is the round going live
                if not mv.any(): continue
                b=int(mv.argmax()); z=np.nonzero((tk>=tk[b])&(tk<=tk[b]+(r['t']+1)*64))[0]; e=int(z[np.argmin(np.hypot(X[z,0]-r['px'],X[z,1]-r['py']))]); Q=X[b:e+1]; a=X[0]; L=float(np.hypot(*(Q[-1]-a)))
                if L<20: continue
                u=(Q[-1]-a)/L; dev=float(abs((Q[:,0]-a[0])*u[1]-(Q[:,1]-a[1])*u[0]).max()); D=np.hypot(*(np.array(SP[m][r['side']])[:,:2]-a).T); y=p['yaw'].to_numpy()[b:e+1]; turn=float(np.abs((y-r['yaw']+180)%360-180).max()); head=float((np.degrees(np.arctan2(u[1],u[0]))-r['yaw']+180)%360-180)
                R.append(dict(map=m,spawn=int(D.argmin())+1,off=round(float(D.min()),1),run=round(L),dev=round(dev,1),turn=round(turn,1),head=round(head,1),**{a:(round(b,3) if isinstance(b,float) else b) for a,b in r.items()}))
            if not left: break
    json.dump(R,open(f'data/spawnruns/{tar}.json','w')); print(tar,'throws',q.height,'measured',len(R),'straight from spawn',sum(r['off']<=12 and r['dev']<=8 and r['turn']<=4 for r in R),flush=True)
for t in sys.argv[1:] or sorted(os.path.basename(f)[7:-8] for f in glob.glob('data/throws_*.parquet') if '_test' not in f):
    if os.path.exists(f'data/raw/{t}.tar') and not os.path.exists(f'data/spawnruns/{t}.json'): run(t)
    elif not os.path.exists(f'data/raw/{t}.tar'): print(t,'no raw file here',flush=True)
print('ALL READ')
