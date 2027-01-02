"""Which CT spots are one player's job, how often a CT is at each, and how many Ts play a spot together.
Usage (from F:/cs2-data): python code/together.py [maps]  ->  data/together.json, which publish.py puts on the positions.
       python code/together.py --buys [maps]  ->  data/together_buys.json: the same for half buys, ecos and pistol rounds, after buys.py
CT: everyone's place 15, 20 and 30 seconds into full-buy rounds while all five live. For who swaps with whom a player counts for the one listed spot nearest to them.
held: any CT on the spot, or on one it is swapped with, whether or not another listed spot is nearer. Spots can be closer together than their own size, and then the nearest one took nearly all of it.
T: how many are together there when a player at the spot first sees an enemy: the middle half of the rounds, and how often he is alone."""
import sys; sys.path.insert(0,'code')
from common import *
import json, itertools, os
NEAR,AT,PACK=320,450,900      # units: on the spot, at it or close by, close enough to play together
RARE,BOTH,SWAP,APART=.6,.1,1.3,1300     # held at once under 60% as often as chance and in under 1 in 10 of the moments either is; the same player uses both through a game this many times as often as two players of his team would; not across the map
KEEP,DRAWS=.8,200               # a pair must pass all of that in this share of the times the matches are drawn again at random, or a few rounds decide it
MIN=15                          # a T spot seen fewer times than this says nothing
def ct(m,pos,P):
    k=len(pos); X=np.array([[p['x'],p['y'],p['z']*1.6] for p in pos]); g=P.filter(pl.col('map_name')==m)
    d=np.linalg.norm(g.select('X','Y','Z').to_numpy().astype(float)[:,None]*[1,1,1.6]-X[None],axis=2); full_=(d<=NEAR).reshape(-1,5,k); n=d.argmin(1); d=d.min(1)
    on=np.where(d<=NEAR,n,-1); H=np.stack([(on.reshape(-1,5)==i).any(1) for i in range(k)],1)
    at=np.where(d<=AT,n,-1).reshape(-1,5); At=np.stack([(at==i).any(1) for i in range(k)],1); both=np.ones((k,k))*9
    for i,j in itertools.combinations(range(k),2): both[i,j]=both[j,i]=(H[:,i]&H[:,j]).mean()/max(1e-9,H[:,i].mean()*H[:,j].mean()) if (At[:,i]&At[:,j]).sum()<BOTH*(At[:,i]|At[:,j]).sum() else 9
    M=np.zeros((g.height,k)); M[on>=0,on[on>=0]]=1; who=g.select(pl.struct('map_uid','team','steamid').rank('dense')).to_series().to_numpy()-1; T=np.zeros((who.max()+1,k)); np.add.at(T,who,M)
    V=T/np.maximum(1,np.bincount(who))[:,None]; team=np.zeros(len(V),int); team[who]=g.select(pl.struct('map_uid','team').rank('dense')).to_series().to_numpy()-1; size=np.bincount(team); Q=np.zeros((len(size),k)); np.add.at(Q,team,V)     # how often each player uses each spot in a game, and his team together
    swap=V.T@V/np.maximum(1e-9,Q.T@(Q/np.maximum(1,size)[:,None]))
    match=g.select(pl.col('map_uid').rank('dense')).to_series().to_numpy()-1; n_=match.max()+1; rm=match[::5]; tm=np.zeros(len(size),int); tm[team[who]]=match; rng=np.random.default_rng(1); sure=np.zeros((k,k))     # rm, tm: the match of each moment and of each team
    for _ in range(DRAWS):
        w=np.bincount(rng.integers(0,n_,n_),minlength=n_).astype(float); h=w[rm]; u=h@H/h.sum(); tog=(H*h[:,None]).T@H/h.sum(); a1=h@At; a2=(At*h[:,None]).T@At; z=w[tm]
        sw=(V*z[team][:,None]).T@V/np.maximum(1e-9,(Q*z[:,None]).T@(Q/np.maximum(1,size)[:,None])); sure+=(tog/np.maximum(1e-9,np.outer(u,u))<=RARE)&(a2<BOTH*(a1[:,None]+a1[None]-a2))&(sw>=SWAP)
    sure/=DRAWS
    G=[[i] for i in range(k)]
    while True:     # join the pair held together least, as long as every spot in the group is a choice against every other
        c=[(max(both[i,j] for i in a for j in b),x,y) for (x,a),(y,b) in itertools.combinations(enumerate(G),2) if all(np.linalg.norm(X[i]-X[j])<APART and swap[i,j]>=SWAP and sure[i,j]>=KEEP for i in a for j in b)]
        if not c or min(c)[0]>RARE: break
        _,x,y=min(c); G[x]+=G.pop(y)
    there=lambda a:full_[:,:,a].any(2).sum(1)     # how many CTs are on any spot of the group
    G=sorted(([float((there(a)>=1).mean()),a] for a in G),key=lambda a:-a[0]); out={}
    for held,a in G:
        for i in a: out[f"{m}|ct|{pos[i]['c']}"]=dict(held=round(held,3),two=round(float((there(a)>=2).sum()/max(1,(there(a)>=1).sum())),3),either=[pos[j]['c'] for j in a if j!=i])
    print('\n##',m,'ct rounds',g.select(pl.struct('map_uid','real_round').n_unique()).item())
    for held,a in G: print('  ',f'{held:.2f}',f"two {out[f'{m}|ct|'+str(pos[a[0]]['c'])]['two']:.2f}",' / '.join(pos[i]['place']+' '+str(pos[i]['c']) for i in a),'|',', '.join(f'{both[i,j]:.2f} swap {swap[i,j]:.1f} sure {sure[i,j]:.2f}' for i,j in itertools.combinations(a,2)))
    return out
def t(m,pos,A,d='contact'):
    meta=json.load(open(f'data/{d}/{m}.json')); B=np.memmap(f'data/{d}/{m}.bin',np.float32,'r').reshape(len(meta),601,10,6); ix={(a['map_uid'],a['real_round']):i for i,a in enumerate(meta)}; out={}
    print('\n##',m,'t')
    for p in pos:
        n=[]; rest=[]
        for a in A.filter((pl.col('map_name')==m)&(pl.col('c')==p['c'])).iter_rows(named=True):
            i=ix[(a['map_uid'],a['real_round'])]; q=B[i,min(600,int(a['t']*8)),5:]; me=meta[i]['ids'].index(a['steamid'])-5; ok=q[:,5]>0; ok[me]=False
            n.append(int((np.linalg.norm((q[ok,:3]-q[me,:3])*[1,1,1.6],axis=1)<=PACK).sum())); rest.append(int(ok.sum()))
        n=np.array(n); alone=float((n==0)[np.array(rest)>0].mean())
        if len(n)>=MIN: out[f"{m}|t|{p['c']}"]=dict(ts=[int(1+np.quantile(n,q,method='nearest')) for q in(.25,.75)],alone=round(alone,3))
        print('  ',p['place'],p['c'],'n',len(n),'together',f'{1+n.mean():.1f}','alone',f'{alone:.2f}',out.get(f"{m}|t|{p['c']}"))
    return out
def players(R):
    P=pl.scan_parquet(C+'positions.parquet').filter(pl.col('t').is_in([15,20,30])&(pl.col('side')=='ct')).join(R.lazy(),on=['map_uid','real_round']).collect()
    return P.filter(pl.col('alive').all().over('map_uid','real_round','t')&(pl.len().over('map_uid','real_round','t')==5)).sort('map_name','map_uid','real_round','t','steamid')
def buys(maps):
    from buys import classes
    S=json.load(open('data/buys.json')); A=pl.read_parquet('data/assign_buys.parquet').filter(pl.col('side')=='t'); K=classes(rounds()); O=json.load(open('data/positions2.json')); maps=maps or sorted(S); F='data/together_buys.json'
    out={k:v for k,v in (json.load(open(F)) if os.path.exists(F) else {}).items() if k.split('|')[0] not in maps}      # the other maps keep what they had
    for b in('half','eco','pistol'):
        P=players(K.filter((pl.col('side')=='ct')&(pl.col('buy')==b)).select('map_uid','real_round','map_name'))
        for m in maps:
            where={sd:{p['c']:p for p in O[f'{m}|{sd}']['pos']+S[m][sd]['extra']} for sd in('ct','t')}; pos={sd:[where[sd][p['c']] for p in S[m][sd]['buys'][b]['pos']] for sd in('ct','t')}; r={}
            if pos['ct'] and P.filter(pl.col('map_name')==m).height>=5*3*40: r.update(ct(m,pos['ct'],P))
            if pos['t']: r.update(t(m,pos['t'],A.filter(pl.col('buy')==b),'contact_rest'))
            out.update({k.replace('|',f'|{b}|',1):v for k,v in r.items()}); out[f'{m}|{b}']={sd:[[p['c'],p['n']] for p in S[m][sd]['buys'][b]['pos']] for sd in('ct','t')}      # what this was worked out for, so bybuy.py can tell when it is out of date
    json.dump(out,open(F,'w')); print(len(out),'entries')
if __name__=='__main__':
    if '--buys' in sys.argv: buys([a for a in sys.argv[1:] if a!='--buys']); sys.exit()
    S=json.load(open('data/positions2.json')); maps=sys.argv[1:] or sorted({k.split('|')[0] for k in S}); A=pl.read_parquet('data/assign2.parquet').filter(pl.col('side')=='t')
    P=players(full(rounds()).select('map_uid','real_round','map_name').filter(pl.col('map_name').is_in(maps))); out={}
    for m in maps: out.update(ct(m,S[m+'|ct']['pos'],P)); out.update(t(m,S[m+'|t']['pos'],A))
    json.dump(out,open('data/together.json','w')); print(len(out),'positions')
