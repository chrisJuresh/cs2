"""How far each published take turns onto the mark as the grenade leaves: the pro's running view against the aim. Only takes made before the crosshair was held still can turn. -> data/capture/turns.json {id: degrees}"""
import sys; sys.path.insert(0,'code')
import json,math
from lift import settle
B=json.load(open('data/capture/results.json')); S=json.load(open('data/site3.json')); T={l['id']:l for M in S.values() for l in M['lineups']}; W=json.load(open('data/capture/release.json')); A=json.load(open('data/capture/alts.json')); L={}; out={}
for i,b in B.items():
    if not b['ok'] or i not in T: continue
    if b['tag'] not in L: L[b['tag']]=json.load(open(f"data/capture/{b['tag']}_log.json"))
    e=[e for e in L[b['tag']] if e['id']==i and e.get('miss')==b['miss'] and e.get('alt')==b.get('alt')]
    if not e or not e[0].get('start') or e[0].get('held'): continue
    k=b.get('alt'); x=dict(rec={},run=W[i]['run'],rel=W[i]) if k is None else A[i][k]
    l,run,_=settle(dict(T[i],**x['rec']),x['run'],x['rel'])
    if not run: continue
    out[i]=round(abs((run['yaw']-l['yaw']+180)%360-180),2)
if __name__=='__main__':
    json.dump(out,open('data/capture/turns.json','w')); q=set()
    for h in('held1','held2','held3'):
        for i in json.load(open(f'data/capture/{h}.json'))['all']:
            q.add(i)
    R=json.load(open('data/capture/user_review.json')); print('takes that can turn',len(out),'of',sum(b['ok'] for b in B.values()))
    for i in R['snap']: print('SNAP',i,out.get(i),'queued' if i in q else 'not queued')
    print('fine:',sorted((out.get(i,0),i) for i in R['fine'])[::-1][:14])
    for lo in(0,.02,.05,.1,.2,.3,.4,.5,1): print('turns of %.2f or more, not queued:'%lo,sum(v>=lo for i,v in out.items() if i not in q))
