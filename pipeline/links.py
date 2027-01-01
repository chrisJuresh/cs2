"""The faint lines between spots: where a CT goes when help is needed elsewhere, and T spots that are played at the same moment by different players.
Usage (from F:/cs2-data): python code/links.py [maps]  ->  data/links/<map>.json, after tracks.py, buys.py and together.py; bybuy.py puts it on the site data.
Follows everyone twice a second until the round is decided. A player counts for the one listed spot nearest to them.
Decided: the bomb is planted, the round ends, a team is down to two players, or there is no time left to plant. After that people save, look for guns and
dropped grenades, or hunt the last player, and where they go says nothing about the setup.
CT: a move counts when a player leaves one part of the map (A, B or the middle) after the first 20 seconds, with at least three CTs alive, and holds a spot in another part soon after.
  Help is needed there when at least two Ts are near, and more than near the spot he left. Ts are near most spots most of the time, and players have habits, so one move proves nothing.
  A line is drawn only when such moves happen clearly more often than they would with the Ts of other rounds at the same second, also when the matches are drawn again at random.
T: both spots filled at once far more often than by chance, and by different players, not by one pack walking through both."""
import sys; sys.path.insert(0,'code')
from common import *
import json, itertools, os, glob
N,LATE,FEW=231,216,3                # half seconds in 115 seconds; no time to plant after this one; a team with fewer players than this has all but lost
NEAR,STAY,SKIP=320,6,20             # units to count as on the spot; half seconds to count as holding it; half seconds at the start that are only running there
SIDE,EARLY,ALIVE,NEXT,CROSS,PRESS=.7,40,3,30,60,1500      # a spot belongs to a site when it is under this share of the distance to the other; half seconds of setting up; CTs alive; half seconds to the next spot, and from site to site; a T this near is a threat
MORE,SURE,OTHER=1.3,.95,60          # CT: times as often as by chance; share of the redrawn matches in which it is still above chance; other rounds to compare with
GAP,PAIR,LIFT,WALK,KEEP=300,.3,1.4,.5,.8      # T: closer spots are one pack, which has its own badge; both filled in this share of the rounds the less used one is; times as often as by chance; most rounds in which one T was on both; share of redrawn matches
LEAST,ROUNDS,TOP=8,40,6             # rounds a line needs; rounds a list needs; lines per list, so that they stay readable
LOW={'de_nuke':{'BombsiteB','Ramp','Secret','Admin','Control','Decon','Vending','Tunnels'}}      # the sites are on top of each other, so distance says nothing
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
def parts(m,pos):     # A, B or the middle
    if m in LOW: return ['B' if p['place'] in LOW[m] else 'A' for p in pos]
    c=pl.read_parquet(C+'place_centers.parquet').filter(pl.col('map_name')==m); a,b=[np.array(c.filter(pl.col('place')==q).select('X','Y').row(0)) for q in('BombsiteA','BombsiteB')]; out=[]
    for p in pos: u,v=[np.hypot(p['x']-q[0],p['y']-q[1]) for q in(a,b)]; out.append('A' if u<SIDE*v else 'B' if v<SIDE*u else 'mid')
    return out
def draws(match,times=200):     # the matches drawn again at random: how often each round is in
    u,ix=np.unique(match,return_inverse=True); g=np.random.default_rng(1); return np.stack([np.bincount(g.integers(0,len(u),len(u)),minlength=len(u))[ix] for _ in range(times)])
def ct(m,B,over,pos,apart,match):
    R=len(B); k=len(pos); area=parts(m,pos); n=on(B,0,pos); up=(B[:,:,:5,3]>0).sum(2); T=B[:,:,5:]; near=np.stack([((np.linalg.norm((T[...,:3]-np.array([p['x'],p['y'],p['z']],np.float32))*W,axis=-1)<=PRESS)&(T[...,3]>0)).sum(2) for p in pos],-1); held=np.zeros(k); mv=[]
    for r in range(R):
        S=[spells(n[r,:,p],over[r]) for p in range(5)]; held[list({c for s in S for c,_,_ in s})]+=1
        for s in S:
            site=None
            for i,(b,got,end) in enumerate(s):
                for a,left,limit in ([(s[i-1][0],s[i-1][2],NEXT)] if i else [])+([(*site[:2],CROSS)] if site and site[2]<i-1 else []):
                    if area[a]!=area[b] and (limit==NEXT or area[b]!='mid') and left>=EARLY and got-left<=limit and up[r,left]>=ALIVE: mv.append((r,a,b,got))
                if area[b]!='mid': site=(b,end,i)
    if not mv: return [],area,0
    r,a,b,g=map(np.array,zip(*mv)); need=lambda q:(near[q,g,b]>=2)&(near[q,g,b]>near[q,g,a]); real=need(r); rng=np.random.default_rng(0); hit=np.zeros(len(r)); seen=np.zeros(len(r))
    for _ in range(OTHER): o=rng.integers(0,R,len(r)); ok=over[o]>g; seen+=ok; hit+=need(o)&ok
    chance=hit/np.maximum(1,seen); D=draws(match); out=[]
    for i,j in sorted(set(zip(a.tolist(),b.tolist()))):
        e=(a==i)&(b==j); rounds_=len(set(r[e&real])); more=real[e].sum()/max(1e-9,chance[e].sum())
        if rounds_<LEAST or more<MORE or pos[j]['c'] in apart.get(pos[i]['c'],[]): continue
        x=D[:,r[e]]; sure=float(((x*real[e]).sum(1)>(x*chance[e]).sum(1)).mean())
        if sure>=SURE: out.append([pos[i]['c'],pos[j]['c'],round(rounds_/held[i],3),rounds_,round(float(more),2),round(sure,2)])
    out.sort(key=lambda l:(-l[3],l[0],l[1])); best=[]     # both directions of a pair are one line
    for l in out:
        if len(best)<TOP and {*l[:2]} not in best: best.append({*l[:2]})
    return [l for l in out if {*l[:2]} in best],area,len(mv)
def t(B,over,pos,match):
    R=len(B); k=len(pos); n=on(B,5,pos); n[np.arange(N)[None]>=over[:,None]]=-1; P=np.stack([n==i for i in range(k)],-1)[:,SKIP:]; H=P.any(2); held=H.sum(1)>=4; stood=P.sum(1)>=2; D=draws(match,100); out=[]
    for a,b in itertools.combinations(range(k),2):
        w=(H[...,a]&H[...,b]).sum(1); both=w>=4; far=np.linalg.norm([pos[a][q]-pos[b][q] for q in 'xyz'])
        def fits(x):
            s=(x*both).sum()/max(1,min((x*held[:,a]).sum(),(x*held[:,b]).sum())); l=(x*w).sum()/max(1e-9,((x[:,None]*H[...,a]).sum(0)*(x[:,None]*H[...,b]).sum(0)).sum()/x.sum()); return s>=PAIR and l>=LIFT,s,l
        ok,share,lift=fits(np.ones(R))
        if not ok or far<GAP or both.sum()<max(LEAST,.1*R): continue
        walk=(stood[...,a]&stood[...,b]).any(1)[both].mean()
        if walk<=WALK and np.mean([fits(x)[0] for x in D])>=KEEP: out.append([pos[a]['c'],pos[b]['c'],round(float(both.mean()),3),round(float(share),3),round(float(lift),1),round(float(walk),2)])
    return sorted(out,key=lambda l:(-l[2],l[0],l[1]))[:TOP]
if __name__=='__main__':
    from buys import classes
    ERA['de_overpass']=(45,57)     # as in contact_prep.py
    S=json.load(open('data/buys.json')); O=json.load(open('data/positions2.json')); T=json.load(open('data/together.json')); TB=json.load(open('data/together_buys.json')); maps=sys.argv[1:] or sorted(S); A=rounds(); os.makedirs('data/links',exist_ok=True)
    K={(u,r,s):b for u,r,s,b in classes(A).select('map_uid','real_round','side','buy').iter_rows()}
    over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}
    for m in maps:
        out={}
        for d,bs in(('contact',['full']),('contact_rest',['half','eco','pistol'])):
            meta=json.load(open(f'data/{d}/{m}.json')); B,dec=load(m,meta,over); match=np.array([a['map_uid'] for a in meta])
            for b,sd in itertools.product(bs,('ct','t')):
                where={p['c']:p for p in O[f'{m}|{sd}']['pos']+S[m][sd]['extra']}; cs=[p['c'] for p in S[m][sd]['buys'][b]['pos']]; pos=[where[c] for c in cs]; L=[]; area=[]; moves=0
                keep=np.array([i for i,a in enumerate(meta) if b=='full' or K.get((a['map_uid'],a['real_round'],sd))==b],int); N2=json.load(open(f'data/names2/{m[3:]}.json',encoding='utf8'))['positions']; nm=lambda c:N2.get(f'{sd}-{c}',{}).get('name',where[c]['place'])
                if len(pos)>1 and len(keep)>=ROUNDS:
                    if sd=='t': L=t(B[keep],dec[keep],pos,match[keep])
                    else: L,area,moves=ct(m,B[keep],dec[keep],pos,{c:((T.get(f'{m}|{sd}|{c}') if b=='full' else TB.get(f'{m}|{b}|{sd}|{c}')) or {}).get('either',[]) for c in cs},match[keep])
                out[f'{b}|{sd}']=dict(of=sorted(cs),rounds=len(keep),links=L)
                print('\n##',m,b,sd,'rounds',len(keep),f'moves {moves}' if sd=='ct' else '',' | '.join(q+': '+', '.join(nm(c)+f" ({where[c]['place']})" for c,z in zip(cs,area) if z==q) for q in('A','mid','B')) if b=='full' and area else '')
                for l in L: print('  ',f'{l[2]:.2f} of rounds held, {l[3]} rounds, x{l[4]}, {l[5]:.2f} sure:' if sd=='ct' else f'in {l[2]:.2f} of rounds, {l[3]:.2f} of the less used, x{l[4]}, one player on both {l[5]:.2f}:',nm(l[0]),'->' if sd=='ct' else '-',nm(l[1]))
        json.dump(out,open(f'data/links/{m}.json','w'))
