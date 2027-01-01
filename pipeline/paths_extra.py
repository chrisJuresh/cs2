"""The same real movement as paths.py, for the spots that only matter on another buy (numbered from 100) and the ones watched from several angles (from 200). Adds them to data/capture/paths.json and leaves the rest alone.
Usage (from F:/cs2-data): python code/paths_extra.py"""
import json, os, numpy as np
B=json.load(open('data/buys.json')); W=json.load(open('data/positions2.json')); F='data/capture/paths.json'; out=json.load(open(F)); N=601; n=0; lost=[]
for mk,M in B.items():
    if not mk.startswith('de_'): continue
    for s in('ct','t'): M[s]['extra']=M[s]['extra']+[p for p in W[f'{mk}|{s}']['pos'] if p['c']>=200]          # and the spots from wide.py
    if not any(M[s]['extra'] for s in('ct','t')): continue
    src=[]
    for d in('contact_rest','contact'):
        meta=json.load(open(f'data/{d}/{mk}.json')); src.append(({(a['map_uid'],a['real_round']):i for i,a in enumerate(meta)},meta,np.memmap(f'data/{d}/{mk}.bin',np.float32,'r',shape=(len(meta),N,10,6))))
    for sd in('ct','t'):
        for p in M[sd]['extra']:
            k=0; seen=set()
            for j0,e in enumerate(p['ex']):          # j0 is the example's own number, the one pos_pick.json and bybuy.py use
                key=(e['steamid'],e['t'],e['x'],e['y']); hit=next((s for s in src if (e['map_uid'],e['real_round']) in s[0]),None)
                if key in seen or not hit: continue          # the same round can sit in two demos
                seen.add(key); ix,meta,D=hit; r=ix[e['map_uid'],e['real_round']]; ids=meta[r]['ids']; f0=round(e['t']*8); a,b=max(0,f0-32),min(N-1,f0+8); i,j=ids.index(e['steamid']),ids.index(e['enemy'])
                P=D[r,a:b+1,i]; Q=D[r,a:b+1,j]; ok=P[:,5]>0; m=int(np.argmin(ok)) if not ok.all() else len(ok); al=Q[:,5]>0; q=int(np.argmin(al)) if not al.all() else len(al)
                assert np.linalg.norm(P[f0-a,:3]-[e['x'],e['y'],e['z']])<2,(mk,sd,p['c'],k)
                out[f"{mk[3:]}|pos-{sd}-{p['c']}"+(f'@{j0}' if j0 else '')]=dict(contact=f0-a,me=np.round(P[:m,:5],2).tolist(),foe=np.round(Q[:min(m,q),:5],2).tolist()); k+=1
            n+=k>0; assert f"{mk[3:]}|pos-{sd}-{p['c']}" in out
            if not k: lost.append((mk,sd,p['c']))
json.dump(out,open(F+'.new','w')); os.replace(F+'.new',F); print('spots',n,'paths in all',len(out),'no round found',lost)
