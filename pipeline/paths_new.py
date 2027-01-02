"""The same real movement as paths.py and paths_extra.py, only for the spots still to be filmed, whatever their number. Touches no other file.
Usage (where data/contact holds every round): python code/paths_new.py <to_film.json> <out.json>"""
import json,os,sys,numpy as np
T=json.load(open(sys.argv[1],encoding='utf8'))['spots']; O=json.load(open('data/positions2.json')); B=json.load(open('data/buys.json')); N=601; out={}; few=[]
for m in sorted({t['map'] for t in T}):
    mk='de_'+m; src=[]
    for d in('contact','contact_rest'):
        f=f'data/{d}/{mk}.json'
        if os.path.exists(f): meta=json.load(open(f)); src.append(({(a['map_uid'],a['real_round']):i for i,a in enumerate(meta)},meta,np.memmap(f'data/{d}/{mk}.bin',np.float32,'r',shape=(len(meta),N,10,6))))
    for t in [t for t in T if t['map']==m]:
        _,sd,c=t['id'].split('-'); p,=[p for p in O[f'{mk}|{sd}']['pos']+B[mk][sd]['extra'] if p['c']==int(c)]; assert np.linalg.norm([p[k]-t[k] for k in 'xyz'])<1,(m,t['id'],'is another spot here'); k=0; seen=set()
        for j0,e in enumerate(p['ex']):          # the example's own number, as in pos_pick.json
            key=(e['steamid'],e['t'],e['x'],e['y']); hit=next((s for s in src if (e['map_uid'],e['real_round']) in s[0]),None)
            if key in seen or not hit: continue
            seen.add(key); ix,meta,D=hit; r=ix[e['map_uid'],e['real_round']]; ids=[str(i) for i in meta[r]['ids']]; f0=round(e['t']*8); a,b=max(0,f0-32),min(N-1,f0+8); i,j=ids.index(str(e['steamid'])),ids.index(str(e['enemy']))
            P=D[r,a:b+1,i]; Q=D[r,a:b+1,j]; ok=P[:,5]>0; n=int(np.argmin(ok)) if not ok.all() else len(ok); al=Q[:,5]>0; q=int(np.argmin(al)) if not al.all() else len(al)
            assert np.linalg.norm(P[f0-a,:3]-[e['x'],e['y'],e['z']])<2,(mk,sd,c,j0)
            out[f"{m}|{t['id']}"+(f'@{j0}' if j0 else '')]=dict(contact=f0-a,me=np.round(P[:n,:5].astype(float),2).tolist(),foe=np.round(Q[:min(n,q),:5].astype(float),2).tolist()); k+=1
        if f"{m}|{t['id']}" not in out or k<6: few.append((m,t['id'],k))
json.dump(out,open(sys.argv[2],'w')); print('spots',len(T),'paths',len(out),'spots with fewer than six',few)
