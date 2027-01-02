"""Molotovs that set off an enemy smoke in mid-flight. A smoke normally goes off once it has come to rest; one that meets a fire stops dead while still moving fast.
Usage (from F:/cs2-data): python code/smokeblock.py  ->  data/smokeblock.json. Check: it must find the Cache roof molotov (fire by [-441,-511])."""
import os; os.environ.setdefault('POLARS_MAX_THREADS','4')
import glob,json,collections,polars as pl,numpy as np
C=['key','rn','type','steamid','side','t','fly','pitch','yaw','sx','sy','sz','x','y','z']
A=pl.concat([pl.scan_parquet(f).filter(pl.col('type').is_in(['smoke','molotov'])).select(*C,tail=pl.col('path').list.tail(9).cast(pl.List(pl.Float64))).with_columns(pl.col('steamid').cast(pl.String)).collect() for f in glob.glob('data/throws_*.parquet') if '_test' not in f],how='diagonal_relaxed').unique(['key','rn','steamid','type','t']).with_columns(m=pl.col('key').str.extract(r'(de_\w+)$'))
s=A.filter((pl.col('type')=='smoke')&(pl.col('tail').list.len()==9)); Q=np.array(s['tail'].to_list()).reshape(-1,3,3); v=np.linalg.norm(Q[:,1]-Q[:,0],axis=1)*64/6; E=s.select('x','y','z').to_numpy(); print('smokes',len(s),'speed just before the end p50/90/99',np.percentile(v,[50,90,99]).round())
MO=A.filter(pl.col('type')=='molotov'); F=collections.defaultdict(list)
for r in MO.select(pl.exclude('tail')).iter_rows(named=True): F[r['key'],r['rn']].append(r)
fast=np.nonzero(v>120)[0]; out=[]; lone=0
for i in fast:
    r=s.row(int(i),named=True); pop=r['t']+r['fly']; c=[f for f in F.get((r['key'],r['rn']),[]) if f['t']+f['fly']-.3<pop<f['t']+f['fly']+7.6 and np.hypot(f['x']-r['x'],f['y']-r['y'])<230 and -700<r['z']-f['z']<160]
    if not c: lone+=1; continue
    f=min(c,key=lambda f:np.hypot(f['x']-r['x'],f['y']-r['y'])); out.append(dict(map=r['m'],enemy=f['side']!=r['side'],fside=f['side'],fire=[round(f[k]) for k in'xyz'],ft=f['t'],who=f['steamid'],fyaw=f['yaw'],fstand=[f['sx'],f['sy'],f['sz']],smoke=[round(r[k]) for k in'xyz'],st=r['t'],speed=round(float(v[i])),key=r['key'],rn=r['rn'],by=r['steamid']))
from scipy.spatial import cKDTree
# where each stopped smoke was meant to go: the same throw when nothing stopped it
stopped=np.zeros(len(s),bool); stopped[fast]=True; a=np.radians(s['yaw'].to_numpy()); mp=s['m'].to_numpy(); P=np.c_[s.select('sx','sy','sz').to_numpy()/26,np.cos(a)*57.3,np.sin(a)*57.3,s['pitch'].to_numpy()]; ok=np.isfinite(P).all(1)&~stopped; row={(k,rn,sid,round(t,3)):i for i,(k,rn,sid,t) in enumerate(zip(s['key'],s['rn'],s['steamid'],s['t']))}; TR={m:(np.nonzero(ok&(mp==m))[0],) for m in set(mp)}; TR={m:(ix,cKDTree(P[ix])) for m,(ix,) in TR.items()}
for o in out:
    i=row[o['key'],o['rn'],o['by'],round(o['st'],3)]; o['aimed']=None
    if not np.isfinite(P[i]).all(): continue
    ix,tr=TR[o['map']]; q=ix[tr.query_ball_point(P[i],1.5)]
    if len(q)<3: continue
    c=np.median(E[q],0); near=np.linalg.norm(E[q]-c,axis=1)<130
    if near.mean()>=.6: o['aimed']=[round(float(x)) for x in c]; o['short']=round(float(np.linalg.norm(E[i]-c)))
json.dump(out,open('data/smokeblock.json','w')); print(len(fast),'stopped dead in flight;',len(out),'in a fire,',sum(o['enemy'] for o in out),'in an enemy fire;',lone,'with no fire found')
S3=json.load(open('data/site3.json')); AD=json.load(open('next/add/add_site3.json')); L=[o for o in out if o['enemy']]; left=list(range(len(L))); G=[]; print('enemy fires with a known target',sum(bool(o['aimed']) for o in L),'of',len(L),'| stopped 200 or more short',sum(o.get('short',0)>=200 for o in L))
while left:
    near=lambda i:[j for j in left if L[j]['map']==L[i]['map'] and L[j]['fside']==L[i]['fside'] and np.linalg.norm(np.subtract(L[j]['fire'],L[i]['fire']))<150]
    b=max((near(i) for i in left),key=len); G.append(b); left=[j for j in left if j not in b]
R=[]
for b in G:
    q=[L[j] for j in b]; k=[o for o in q if o['aimed']]; z=[o for o in k if o['short']>=200]
    if len(z)<2 and not(q[0]['map']=='de_cache' and q[0]['fire'][0]<-400 and q[0]['fire'][2]>2300): continue
    md=lambda g,k:[round(float(v)) for v in np.median([o[k] for o in g],0)]; f=md(q,'fire'); m=q[0]['map']
    e=MO.filter((pl.col('m')==m)&(pl.col('side')==q[0]['fside'])&((pl.col('x')-f[0])**2+(pl.col('y')-f[1])**2<120**2)&((pl.col('z')-f[2]).abs()<120)); ids=[l['id']+t for S,t in((S3,''),(AD,'*')) for l in S[m]['lineups'] if l['type']=='molotov' and l['side']==q[0]['fside'] and np.hypot(l['land'][0]-f[0],l['land'][1]-f[1])<120 and abs(l['land'][2]-f[2])<120]
    R.append((len(z),f"{m[3:]} {q[0]['fside']} fire {f} thrown {e.height}x{e['steamid'].n_unique()}p | stopped {len(q)}, target known {len(k)}, never got there {len(z)} by {len({o['who'] for o in z})}p"+(f" | meant {md(z,'aimed')} popped {md(z,'smoke')} | fire {np.median([o['ft'] for o in z]):.0f} s smoke {np.median([o['st'] for o in z]):.0f} s" if z else '')+' | '+' '.join(ids[:5])))
for _,l in sorted(R,reverse=True)[:34]: print(l)
