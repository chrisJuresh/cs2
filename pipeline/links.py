"""The faint lines between spots: CT spots one player often moves between in a round, and T spots that are often filled at the same moment.
Usage (from F:/cs2-data): python code/links.py [maps]  ->  data/links.json, after buys.py and together.py; bybuy.py puts it on the site data.
Follows everyone from 10 to 75 seconds into the round, twice a second. A player counts for the one listed spot nearest to them."""
import sys; sys.path.insert(0,'code')
from common import *
import json, itertools, os
NEAR,STAY,SKIP=320,6,20             # units to count as on the spot; half seconds to count as holding it; half seconds at the start that are only running there
AWAY,MOVE,OFTEN=550,.25,.1          # CT: closer spots are one place; moved between in a quarter of the rounds the less used one is held, and in a tenth of all rounds
GAP,PAIR,LIFT=300,.3,1.4            # T: closer spots are one pack, which has its own badge; both filled in this share of the rounds the less used one is, and this many times as often as by chance
LEAST,ROUNDS,TOP=10,40,6            # rounds a pair needs; rounds a map needs; lines per map, so that they stay readable
def spells(s):     # (spot, first, last) for every stay that is long enough
    cut=np.flatnonzero(np.diff(s))+1; return [(int(s[a]),a,b) for a,b in zip(np.r_[0,cut],np.r_[cut,len(s)]) if s[a]>=0 and b-a>=STAY and b>SKIP]
def on(B,keep,o,pos):     # rounds x half seconds x 5 players: which spot each one is on
    Q=np.array(B[keep][:,::4,o:o+5][...,[0,1,2,5]]); w=np.array([1,1,1.6],np.float32); d=np.stack([np.linalg.norm((Q[...,:3]-np.array([p['x'],p['y'],p['z']],np.float32))*w,axis=-1) for p in pos],-1)
    return np.where((d.min(-1)<=NEAR)&(Q[...,3]>0),d.argmin(-1),-1)
def pairs(sd,n,pos,apart):
    k=len(pos); R=len(n); held=np.zeros(k); both=np.zeros((k,k)); lift=np.full((k,k),9.); far=lambda a,b:np.linalg.norm([pos[a][q]-pos[b][q] for q in 'xyz']); out=[]
    if sd=='ct':
        for r in n:
            S=[[c for c,_,_ in spells(s)] for s in r.T]; here={c for s in S for c in s}; held[list(here)]+=1
            for a,b in {tuple(sorted(x)) for s in S for x in zip(s,s[1:]) if x[0]!=x[1]}: both[a,b]+=1
    else:
        H=np.stack([(n==i).any(2) for i in range(k)],-1)[:,SKIP:]; held=(H.sum(1)>=4).sum(0).astype(float)
        for a,b in itertools.combinations(range(k),2): w=H[...,a]&H[...,b]; both[a,b]=(w.sum(1)>=4).sum(); lift[a,b]=w.sum()/max(1e-9,(H[...,a].mean(0)*H[...,b].mean(0)).sum()*R)
    for a,b in itertools.combinations(range(k),2):
        share=both[a,b]/max(1,min(held[a],held[b])); ok=share>=MOVE and far(a,b)>=AWAY and pos[b]['c'] not in apart.get(pos[a]['c'],[]) if sd=='ct' else share>=PAIR and far(a,b)>=GAP and lift[a,b]>=LIFT
        if ok and both[a,b]>=max(LEAST,OFTEN*R): out.append([pos[a]['c'],pos[b]['c'],round(float(both[a,b]/R),3),round(float(share),3),round(float(lift[a,b]),1),int(far(a,b))])
    return sorted(out,key=lambda l:(-l[2],l[0],l[1]))[:TOP]
if __name__=='__main__':
    from buys import classes
    S=json.load(open('data/buys.json')); O=json.load(open('data/positions2.json')); T=json.load(open('data/together.json')); TB=json.load(open('data/together_buys.json')); maps=sys.argv[1:] or sorted(S); F='data/links.json'
    K={(u,r,s):b for u,r,s,b in classes(rounds()).select('map_uid','real_round','side','buy').iter_rows()}; out={k:v for k,v in (json.load(open(F)) if os.path.exists(F) else {}).items() if k.split('|')[0] not in maps}
    for m in maps:
        for d,bs in(('contact',['full']),('contact_rest',['half','eco','pistol'])):
            meta=json.load(open(f'data/{d}/{m}.json')); B=np.memmap(f'data/{d}/{m}.bin',np.float32,'r').reshape(len(meta),601,10,6)
            for b,sd in itertools.product(bs,('ct','t')):
                where={p['c']:p for p in O[f'{m}|{sd}']['pos']+S[m][sd]['extra']}; cs=[p['c'] for p in S[m][sd]['buys'][b]['pos']]; pos=[where[c] for c in cs]
                keep=np.array([i for i,a in enumerate(meta) if b=='full' or K.get((a['map_uid'],a['real_round'],sd))==b],int); apart={c:((T.get(f'{m}|{sd}|{c}') if b=='full' else TB.get(f'{m}|{b}|{sd}|{c}')) or {}).get('either',[]) for c in cs}
                L=pairs(sd,on(B,keep,5*(sd=='t'),pos),pos,apart) if len(pos)>1 and len(keep)>=ROUNDS else []; out[f'{m}|{b}|{sd}']=dict(of=sorted(cs),rounds=len(keep),links=L)
                N=json.load(open(f'data/names2/{m[3:]}.json',encoding='utf8'))['positions']; nm=lambda c:N.get(f'{sd}-{c}',{}).get('name',where[c]['place'])
                print('\n##',m,b,sd,'rounds',len(keep)); [print('  ',f'in {l[2]:.2f} of rounds, {l[3]:.2f} of the less used, x{l[4]}, {l[5]} apart:',nm(l[0]),'-',nm(l[1])) for l in L]
    json.dump(out,open(F,'w')); print(len(out),'lists')
