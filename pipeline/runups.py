"""Work out how the player was really moving into each running throw, from the 8 Hz tracks.
-> data/capture/runups.json {id: [start xyz, movement keys, yaw to hold while running, speed, straightness]}"""
import polars as pl, json, glob, math, numpy as np, collections
D=json.load(open('data/site2.frozen.json')); need=[(m,l) for m,M in D.items() for l in M['lineups'] if l['move']!='stand']
want=pl.DataFrame([dict(id=l['id'],key=l['key'],rn=int(l['rn']),steamid=str(l['steamid']),at=float(l['at'])) for m,l in need]).with_columns(pl.col('rn').cast(pl.Int32))
T=pl.scan_parquet('data/frames/*.parquet').join(want.lazy(),on=['key','rn','steamid']).filter((pl.col('f')>=pl.col('at')*8-20)&(pl.col('f')<=pl.col('at')*8+6)).select('id','f','X','Y','Z','yaw').collect().sort('id','f')
G={k[0]:g.to_numpy()[:,1:].astype(float) for k,g in T.group_by('id')}
KEYS=['forward','forward-left','left','back-left','back','back-right','right','forward-right']; out={}; res=[]; why=collections.Counter()
for m,l in need:
    g=G.get(l['id']); s=np.array(l['stand'])
    if g is None: why['no track']+=1; continue
    i=int(np.argmin(np.hypot(g[:,1]-s[0],g[:,2]-s[1])))
    if math.hypot(g[i,1]-s[0],g[i,2]-s[1])>45 or i<2: why['not at the spot']+=1; continue
    a=g[max(0,i-2)]; v=np.array([g[i,1]-a[1],g[i,2]-a[2]]); n=np.hypot(*v)
    if n<8: why['barely moving']+=1; continue
    u=v/n; speed=n/((g[i,0]-a[0])/8); start=None
    for j in range(i-1,-1,-1):       # furthest earlier point still on a straight line into the throw
        w=np.array([s[0]-g[j,1],s[1]-g[j,2]]); d=np.hypot(*w)
        if d<20: continue
        off=abs(w[0]*u[1]-w[1]*u[0])
        if off>10 or abs(g[j,3]-s[2])>14 or d>230 or w@u<0: break
        start=[float(x) for x in g[j,1:4]]; dist=float(d); w0=w
    if start is None: why['not straight']+=1; start=[float(s[0]-u[0]*40),float(s[1]-u[1]*40),float(s[2])]; w0=u*40; dist=40
    mv=math.degrees(math.atan2(w0[1],w0[0])); rel=(mv-l['yaw']+180)%360-180; k=round(rel/45)%8; r=(rel-round(rel/45)*45); res.append(abs(r))
    out[l['id']]=dict(start=start,keys=KEYS[k],yaw=round((mv-round(rel/45)*45+180)%360-180,2),off=round(r,1),speed=round(speed),dist=round(dist,1))
json.dump(out,open('data/capture/runups.json','w'))
print(len(need),'moving throws,',len(out),'solved',dict(why)); print('off-key angle p50/75/90',np.percentile(res,[50,75,90]).round(1)); print('run-in p10/50/90',np.percentile([o['dist'] for o in out.values()],[10,50,90]).round())
old=[(l['dir'],out[l['id']]['keys']) for m,l in need if l['dir'] and l['id'] in out]; print('same keys as the earlier estimate: %.0f%% of %d'%(100*np.mean([a==b for a,b in old]),len(old)))
