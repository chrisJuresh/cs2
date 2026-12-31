"""The real movement around each pictured first contact: 4 seconds before to 1 second after, player and enemy.
Usage (from F:/cs2-data): python code/paths.py  ->  data/capture/paths.json"""
import sys; sys.path.insert(0,'code')
from common import *
import json, os
S=json.load(open('data/site2.frozen.json')); out={}; N=601
for mk,M in S.items():
    meta=json.load(open(f'data/contact/{mk}.json')); ix={(a['map_uid'],a['real_round']):i for i,a in enumerate(meta)}; D=np.memmap(f'data/contact/{mk}.bin',np.float32,'r',shape=(len(meta),N,10,6))
    for sd in('ct','t'):
        for p in M['sides'][sd]['pos']:
            for k,e in enumerate(p['ex']):
             r=ix[e['map_uid'],e['real_round']]; ids=meta[r]['ids']; f0=round(e['t']*8); a,b=max(0,f0-32),min(N-1,f0+8); i,j=ids.index(e['steamid']),ids.index(e['enemy'])
             P=D[r,a:b+1,i]; Q=D[r,a:b+1,j]; ok=P[:,5]>0; n=int(np.argmin(ok)) if not ok.all() else len(ok)
             alive=Q[:,5]>0; nq=int(np.argmin(alive)) if not alive.all() else len(alive)
             assert np.linalg.norm(P[f0-a,:3]-[e['x'],e['y'],e['z']])<2
             out[f"{mk[3:]}|pos-{sd}-{p['c']}"+(f'@{k}' if k else '')]=dict(contact=f0-a,me=np.round(P[:n,:5],2).tolist(),foe=np.round(Q[:min(n,nq),:5],2).tolist())
json.dump(out,open('data/capture/paths.json','w')); print(len(out),'paths; shortest',min(len(v['me']) for v in out.values()),'samples; median distance moved',np.median([np.linalg.norm(np.subtract(v['me'][v['contact']][:2],v['me'][0][:2])) for v in out.values()]))
