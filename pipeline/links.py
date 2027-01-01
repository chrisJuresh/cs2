"""The faint lines between spots: where a CT goes when help is needed elsewhere, and T spots that are often filled at the same moment.
Usage (from F:/cs2-data): python code/links.py [maps]  ->  data/links.json, after tracks.py, buys.py and together.py; bybuy.py puts it on the site data.
Follows everyone twice a second from 10 seconds into the round until the round is decided. A player counts for the one listed spot nearest to them.
Decided: the bomb is planted, the round ends, a team is down to two players, or there is no time left to plant. After that people save, look for guns and
dropped grenades, or hunt the last player, and where they go says nothing about the setup.
A CT's move is a rotation when the other place needs help and is not lost yet. Going to a site that is already taken, with everyone else, is not one:
  he holds one spot and then the other, at least 3 seconds each, and gets there before the round is decided;
  at least four CTs live when he leaves;
  no more than two CTs arrive there together;
  at least two Ts are near where he goes, and more than near where he was."""
import sys; sys.path.insert(0,'code')
from common import *
import json, itertools, os, glob
N,LATE,FEW=231,216,3                # half seconds in 115 seconds; no time to plant after this one; a team with fewer players than this has all but lost
NEAR,STAY,SKIP=320,6,20             # units to count as on the spot; half seconds to count as holding it; half seconds at the start that are only running there
AWAY,ALIVE,JOIN,WITH,SPAN,PRESS=700,4,2,900,16,1500      # CT: closer spots are one place; CTs alive; most that arrive; units around the new spot that count as there; half seconds that count as together; a T this near is a threat
MOVE,OFTEN=.04,.015                 # CT: in this share of the rounds someone holds the first spot, and of all rounds. Help is needed in few rounds and there are many places to go, so these are low
GAP,PAIR,LIFT=300,.3,1.4            # T: closer spots are one pack, which has its own badge; both filled in this share of the rounds the less used one is, and this many times as often as by chance
LEAST,ROUNDS,TOP=8,40,6             # rounds a line needs; rounds a map needs; lines per map, so that they stay readable
W=np.array([1,1,1.6],np.float32)
def spells(s,end):     # (spot, first, last) for every stay that is long enough, until the round is decided
    s=s[:end]; cut=np.flatnonzero(np.diff(s))+1; return [(int(s[a]),a,b) for a,b in zip(np.r_[0,cut],np.r_[cut,len(s)]) if s[a]>=0 and b-a>=STAY and b>SKIP] if len(s) else []
def load(m,meta,over):     # rounds x half seconds x 10 players x (x, y, z, hp), CTs first, and the half second the round is decided
    ix=pl.DataFrame([(a['key'],a['rn'],i) for i,a in enumerate(meta)],schema={'key':pl.String,'rn':pl.Int32,'i':pl.Int64},orient='row'); who=pl.DataFrame([(i,s,j) for i,a in enumerate(meta) for j,s in enumerate(a['ids'])],schema={'i':pl.Int64,'steamid':pl.String,'j':pl.Int64},orient='row'); B=np.zeros((len(meta),N,10,4),np.float32)
    for f in sorted(glob.glob('data/tracks/*.parquet')):
        d=pl.scan_parquet(f).join(ix.lazy(),on=['key','rn']).join(who.lazy(),on=['i','steamid']).filter(pl.col('f')<N).collect(); B[d['i'].to_numpy(),d['f'].to_numpy(),d['j'].to_numpy()]=d.select('X','Y','Z',pl.col('hp').cast(pl.Float32)).to_numpy()
    assert (B[:,0,:,3]>0).all(1).mean()>.98,f'{m}: rounds without tracks'
    up=B[...,3]>0; few=(up[:,:,:5].sum(2)<FEW)|(up[:,:,5:].sum(2)<FEW); few[:,LATE]=True; return B,np.minimum(few.argmax(1),[over[a['map_uid'],a['real_round']] for a in meta])
def on(B,o,pos):     # rounds x half seconds x 5 players: which spot each one is on
    Q=B[:,:,o:o+5]; d=np.stack([np.linalg.norm((Q[...,:3]-np.array([p['x'],p['y'],p['z']],np.float32))*W,axis=-1) for p in pos],-1)
    return np.where((d.min(-1)<=NEAR)&(Q[...,3]>0),d.argmin(-1),-1)
def moves(B,over,n,pos,why=None):     # rounds each spot is held in, and in how many of them someone rotates from one to the other
    k=len(pos); X=np.array([[p['x'],p['y'],p['z']] for p in pos],np.float32); far=np.linalg.norm(X[:,None]-X[None],axis=-1); held=np.zeros(k); go=np.zeros((k,k)); why={} if why is None else why
    for r in range(len(n)):
        S=[spells(n[r,:,p],over[r]) for p in range(5)]; held[list({c for s in S for c,_,_ in s})]+=1; seen=set(); P=B[r]; ok=P[...,3]>0
        for p,s in enumerate(S):
            for (a,_,left),(b,got,_) in zip(s,s[1:]):
                if a==b or far[a,b]<AWAY: continue
                there=lambda i:(np.linalg.norm((P[i,:5,:3]-X[b])*W,axis=-1)<=WITH)&ok[i,:5]
                came=(there(min(N-1,got+SPAN//2))&~there(max(0,min(left,got-SPAN)))).sum(); T=P[got,5:,:3][ok[got,5:]]; at=lambda c:(np.linalg.norm((T-X[c])*W,axis=-1)<=PRESS).sum()
                no='few alive' if ok[left,:5].sum()<ALIVE else 'everyone goes' if came>JOIN else 'no need' if at(b)<2 or at(b)<=at(a) else 'rotation'; why[no]=why.get(no,0)+1
                if no=='rotation': seen.add((a,b))
        for a,b in seen: go[a,b]+=1
    return held,go,far
def ct(B,over,pos,apart):
    R=len(B); why={}; held,go,far=moves(B,over,on(B,0,pos),pos,why); k=len(pos); out=[]
    for a,b in itertools.permutations(range(k),2):
        if go[a,b]>=max(LEAST,OFTEN*R) and go[a,b]>=MOVE*held[a] and pos[b]['c'] not in apart.get(pos[a]['c'],[]): out.append([pos[a]['c'],pos[b]['c'],round(float(go[a,b]/held[a]),3),round(float(go[a,b]/R),3),int(far[a,b])])
    out.sort(key=lambda l:(-l[3],l[0],l[1])); best=[]     # both directions of a pair are one line
    for l in out:
        if len(best)<TOP and {*l[:2]} not in best: best.append({*l[:2]})
    return [l for l in out if {*l[:2]} in best],why
def t(B,over,pos):
    R=len(B); k=len(pos); n=on(B,5,pos); n[np.arange(N)[None]>=over[:,None]]=-1; H=np.stack([(n==i).any(2) for i in range(k)],-1)[:,SKIP:]; held=(H.sum(1)>=4).sum(0); out=[]
    for a,b in itertools.combinations(range(k),2):
        w=H[...,a]&H[...,b]; both=(w.sum(1)>=4).sum(); share=both/max(1,min(held[a],held[b])); lift=w.sum()/max(1e-9,(H[...,a].mean(0)*H[...,b].mean(0)).sum()*R); far=np.linalg.norm([pos[a][q]-pos[b][q] for q in 'xyz'])
        if share>=PAIR and far>=GAP and lift>=LIFT and both>=max(LEAST,.1*R): out.append([pos[a]['c'],pos[b]['c'],round(float(both/R),3),round(float(share),3),round(float(lift),1),int(far)])
    return sorted(out,key=lambda l:(-l[2],l[0],l[1]))[:TOP]
if __name__=='__main__':
    from buys import classes
    ERA['de_overpass']=(45,57)     # as in contact_prep.py
    S=json.load(open('data/buys.json')); O=json.load(open('data/positions2.json')); T=json.load(open('data/together.json')); TB=json.load(open('data/together_buys.json')); maps=sys.argv[1:] or sorted(S); F='data/links.json'; A=rounds()
    K={(u,r,s):b for u,r,s,b in classes(A).select('map_uid','real_round','side','buy').iter_rows()}; out={k:v for k,v in (json.load(open(F)) if os.path.exists(F) else {}).items() if k.split('|')[0] not in maps}
    over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}
    for m in maps:
        for d,bs in(('contact',['full']),('contact_rest',['half','eco','pistol'])):
            meta=json.load(open(f'data/{d}/{m}.json')); B,dec=load(m,meta,over)
            for b,sd in itertools.product(bs,('ct','t')):
                where={p['c']:p for p in O[f'{m}|{sd}']['pos']+S[m][sd]['extra']}; cs=[p['c'] for p in S[m][sd]['buys'][b]['pos']]; pos=[where[c] for c in cs]; L=[]; why={}
                keep=np.array([i for i,a in enumerate(meta) if b=='full' or K.get((a['map_uid'],a['real_round'],sd))==b],int)
                if len(pos)>1 and len(keep)>=ROUNDS:
                    if sd=='t': L=t(B[keep],dec[keep],pos)
                    else: L,why=ct(B[keep],dec[keep],pos,{c:((T.get(f'{m}|{sd}|{c}') if b=='full' else TB.get(f'{m}|{b}|{sd}|{c}')) or {}).get('either',[]) for c in cs})
                out[f'{m}|{b}|{sd}']=dict(of=sorted(cs),rounds=len(keep),links=L); N2=json.load(open(f'data/names2/{m[3:]}.json',encoding='utf8'))['positions']; nm=lambda c:N2.get(f'{sd}-{c}',{}).get('name',where[c]['place'])
                print('\n##',m,b,sd,'rounds',len(keep),why or ''); [print('  ',f'{l[2]:.2f} of rounds held, {l[3]:.2f} of all, {l[4]} apart:' if sd=='ct' else f'in {l[2]:.2f} of rounds, {l[3]:.2f} of the less used, x{l[4]}, {l[5]} apart:',nm(l[0]),'->' if sd=='ct' else '-',nm(l[1])) for l in L]
    json.dump(out,open(F,'w')); print(len(out),'lists')
