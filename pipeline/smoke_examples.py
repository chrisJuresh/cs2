"""Real moments for the positions that usually have a smoke or fire in view: it was up in that very round, and the enemy still came into view clear of it.
Usage (from F:/cs2-data): python code/smoke_examples.py  ->  data/capture/paths_smoke.json, after always_pick.py; then node render/poscams.mjs <map> smoke"""
import sys; sys.path.insert(0,'code')
import json,glob,os,math,collections,numpy as np,polars as pl
from always import inside
C='data/clean/'; N=601; KEEP=4; LEAD=dict(smoke=1.2,molotov=.5); out={}; pick=json.load(open('data/capture/pos_pick.json')); paths=json.load(open('data/capture/paths.json'))
def behind(eye,foe,S):
    a=np.array(eye)+[0,0,62]
    for h in(20,60):
        b=np.array(foe)+[0,0,h]; d=b-a
        for s in S:
            if s[0]!='smoke': continue
            c=np.array(s[3:6])+[0,0,60]; t=max(0,min(1,((c-a)@d)/(d@d))); q=a+t*d-c; q[2]*=1.25
            if np.linalg.norm(q)<165: return True
    return False
for f in sorted(glob.glob('data/always/*.json')):
    if f.endswith('_raw.json'): continue
    m=f.replace('\\','/').split('/')[-1][:-5]; mk='de_'+m; want={i:x for i,x in json.load(open(f)).items() if i.startswith('pos')}
    if not want: continue
    U={}
    for u,r,k,a,b,x,y,z in pl.scan_parquet(C+'utility.parquet').filter(pl.col('map_uid').str.ends_with(mk)&pl.col('type').is_in(['smoke','molotov'])).select('map_uid','real_round','type','t_start','t_end','x','y','z').drop_nulls().collect().iter_rows(): U.setdefault((u,r),[]).append((k,a,b,x,y,z))
    R={}
    for g in glob.glob(f'data/contact/{m}_contacts*.json'):
        for c in json.load(open(g)): R[c[0],c[1],str(c[2]),round(c[4],3)]=c
    A=pl.concat([pl.read_parquet('data/assign2.parquet').filter(pl.col('map_name')==mk).select('map_uid','real_round','steamid','side','c','t'),pl.read_parquet('data/assign_buys.parquet').filter((pl.col('map_name')==mk)&pl.col('c').is_between(100,199)).select('map_uid','real_round','steamid','side','c','t')]).unique()
    src=[]
    for d in('contact_rest','contact'):
        if os.path.exists(f'data/{d}/{mk}.json'): meta=json.load(open(f'data/{d}/{mk}.json')); src.append(({(a['map_uid'],a['real_round']):i for i,a in enumerate(meta)},meta,np.memmap(f'data/{d}/{mk}.bin',np.float32,'r',shape=(len(meta),N,10,6))))
    for i,x in want.items():
        _,sd,c=i.split('-'); k=pick.get(f'{m}|{i}'); v=paths[f'{m}|{i}'+(f'@{k}' if k else '')]; me=v['me'][v['contact']]; cand=[]
        for u,r,s,t in A.filter((pl.col('side')==sd)&(pl.col('c')==int(c))).select('map_uid','real_round','steamid','t').iter_rows():
            q=R.get((u,r,str(s),round(t,3)))
            if not q: continue
            up=[s for s in U.get((u,r),()) if s[1]+LEAD[s[0]]<=t and t<=s[2]-.6]; mine=[s for s in up if any(s[0]==w['kind'] and math.dist(s[3:6],w['at'])<200 for w in x['use'])]; pose=q[5:10]
            if not mine or not inside(pose,np.array([s[3:6] for s in mine])).all() or behind(pose[:3],q[11:14],up): continue
            cand.append((math.dist(pose[:3],me[:3])/40+abs((pose[4]-me[4]+180)%360-180)/8+abs(pose[3]-me[3])/8+(3-min(3,len(mine)))*.5,q,[s for s in up if inside(pose,np.array([s[3:6]]))[0]]))
        cand.sort(key=lambda z:z[0]); n=0; seen=set()
        for sc,q,S in cand:
            if (q[0],q[1]) in seen or n==KEEP: continue
            hit=next((s for s in src if (q[0],q[1]) in s[0]),None)
            if not hit: continue
            seen.add((q[0],q[1])); ix,meta,D=hit; r=ix[q[0],q[1]]; ids=[str(z) for z in meta[r]['ids']]; f0=round(q[4]*8); a,b=max(0,f0-32),min(N-1,f0+8); p,e=ids.index(str(q[2])),ids.index(str(q[10])); P=D[r,a:b+1,p]; Q=D[r,a:b+1,e]; ok=P[:,5]>0; z=int(np.argmin(ok)) if not ok.all() else len(ok); al=Q[:,5]>0; y=int(np.argmin(al)) if not al.all() else len(al)
            if z<=f0-a or y<=f0-a: continue
            out[f'{m}|{i}@{50+n}']=dict(contact=f0-a,me=np.round(P[:z,:5],2).tolist(),foe=np.round(Q[:min(z,y),:5],2).tolist(),props=[dict(kind=s[0],at=[round(float(w),1) for w in s[3:6]]) for s in S][:4]); n+=1
        print(m,i,'rounds like that',len(cand),'taken',n,'nearest %.1f'%(cand[0][0] if cand else -1),'things up',[len(out[f'{m}|{i}@{50+j}']['props']) for j in range(n)],flush=True)
json.dump(out,open('data/capture/paths_smoke.json','w'))
