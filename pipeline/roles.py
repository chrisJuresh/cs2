"""Which CT spots are one player's, as five colours per map.
Usage (from F:/cs2-data): python code/roles.py [maps]  ->  data/roles/<map>.json, after tracks.py, buys.py and links.py.
Every full-buy round, until it is decided, gives its five CTs one job each. A job is a set of spots and how much time is spent on each, learned from all rounds at once.
Spots one player moves between are one job. So are spots far apart that a player picks between from round to round, because only one of them is filled at a time.
Two team mates who trade places still fill both spots every round, so those stay two jobs. A player leans a little towards the job he had in the other rounds of the game (STICK);
leaning on that more makes swaps vanish into one job and gives a different answer from every start.
Then python code/roles.py --colours [maps] gives each player a colour, so that players whose spots are close together or shared get the colours that differ most."""
import sys; sys.path.insert(0,'code')
from links import *
from scipy.optimize import linear_sum_assignment as lsa
AT,STICK,STARTS,SHOW=450,.15,8,.24     # units to count as at the spot; how much the rest of the game counts; random starts, the best one wins; smallest share of a spot that gets a colour. What the others have left is not handed to them: app.js shows it in grey
def times(B,dec,pos):     # rounds x 5 players x spots: half seconds on each, after the run from spawn and until the round is decided
    Q=B[:,:,:5]; d=np.stack([np.linalg.norm((Q[...,:3]-np.array([p['x'],p['y'],p['z']],np.float32))*W,axis=-1) for p in pos],-1); n=np.where((d.min(-1)<=AT)&(Q[...,3]>0),d.argmin(-1),-1)
    n[:,:SKIP]=-1; n[np.arange(N)[None]>=dec[:,None]]=-1; return np.stack([(n==i).sum(1) for i in range(len(pos))],-1).astype(float)
def fit(V,game,seed,K=5,turns=40):     # V: share of a player's time on each spot; game: one number for each player in each game
    rng=np.random.default_rng(seed); k=V.shape[2]; who=np.stack([rng.permutation(5) for _ in range(len(V))]); P=rng.dirichlet(np.ones(k)*.5,K)+.02; P/=P.sum(1,keepdims=True); C_=np.zeros((game.max()+1,K)); np.add.at(C_,(game,who),1); last=-1e18
    for turn in range(turns):
        L=V@np.log(P).T; score=0
        for r in range(len(V)):
            C_[game[r],who[r]]-=1; s=L[r]+(STICK*np.log((C_[game[r]]+.5)/(C_[game[r]].sum(1,keepdims=True)+.5*K)) if turn>3 else 0); who[r]=lsa(-s)[1]; C_[game[r],who[r]]+=1; score+=s[np.arange(5),who[r]].sum()
        P=np.stack([V[who==j].sum(0) for j in range(K)])+.5; P/=P.sum(1,keepdims=True)
        if turn>6 and abs(score-last)<1e-5*abs(score): break
        last=score
    return score,who
def far(hexes):     # how different each two colours look (distance in OKLab)
    lin=lambda c:np.where(c<=.04045,c/12.92,((c+.055)/1.055)**2.4); L=lin(np.array([[int(h[i:i+2],16)/255 for i in(1,3,5)] for h in hexes]))
    o=np.cbrt(L@np.array([[.4122214708,.5363325363,.0514459929],[.2119034982,.6806995451,.1073969566],[.0883024619,.2817188376,.6299787005]]).T)@np.array([[.2104542553,.793617785,-.0040720468],[1.9779984951,-2.428592205,.4505937099],[.0259040371,.7827717662,-.808675766]]).T; return np.linalg.norm(o[:,None]-o[None],axis=2)*100
def colours(maps):
    F=far(['#ff4a3d','#ffdf2b','#1fce5c','#1ea7ff','#e45bff']); O=json.load(open('data/positions2.json')); S=json.load(open('data/buys.json'))
    for m in maps:
        f=f'data/roles/{m}.json'; R=json.load(open(f)); where={p['c']:p for p in O[f'{m}|ct']['pos']+S[m]['ct']['extra']}; cs=list(R['spots']); near=np.zeros((5,5))
        for a in cs:
            for b in cs:
                d=np.linalg.norm([where[int(a)][q]-where[int(b)][q] for q in 'xyz'])
                for i,s in R['spots'][a]:
                    for j,t in R['spots'][b]:
                        if i!=j: near[i,j]+=s*t*(4 if a==b else np.exp(-d/500))
        best=min(itertools.permutations(range(5)),key=lambda p:sum(near[i,j]/F[p[i],p[j]] for i in range(5) for j in range(5) if i!=j)); R['spots']={c:[[int(best[j]),s] for j,s in v] for c,v in R['spots'].items()}; json.dump(R,open(f,'w')); print(m,best)
if __name__=='__main__' and '--colours' in sys.argv: colours([a for a in sys.argv[1:] if a!='--colours'] or sorted(json.load(open('data/buys.json')))); sys.exit()
if __name__=='__main__':
    A=rounds(); S=json.load(open('data/buys.json')); O=json.load(open('data/positions2.json')); os.makedirs('data/roles',exist_ok=True)
    over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}
    for m in sys.argv[1:] or sorted(S):
        meta=json.load(open(f'data/contact/{m}.json')); B,dec=load(m,meta,over); cs=[p['c'] for p in S[m]['ct']['buys']['full']['pos']]; where={p['c']:p for p in O[f'{m}|ct']['pos']+S[m]['ct']['extra']}; pos=[where[c] for c in cs]; N2=json.load(open(f'data/names2/{m[3:]}.json',encoding='utf8'))['positions']
        T=times(B,dec,pos); ix={}; game=np.array([[ix.setdefault((a['map_uid'],s),len(ix)) for s in a['ids'][:5]] for a in meta]); F=sorted((fit(T/np.maximum(1,T.sum(2,keepdims=True)),game,s) for s in range(STARTS)),key=lambda f:-f[0]); who=F[0][1]; J=np.stack([(T*(who==j)[:,:,None]).sum((0,1)) for j in range(5)])
        same=[]; 
        for f in F[1:4]: c=np.array([[((who==i)&(f[1]==j)).sum() for j in range(5)] for i in range(5)]); a,b=lsa(-c); same.append(c[a,b].sum()/who.size)
        side=np.array([{'A':-1,'mid':0,'B':1}[q] for q in parts(m,pos)]); J=J[np.argsort((J*side).sum(1)/J.sum(1),kind='stable')]; share=J/J.sum(0); out={}     # from A to B, so a colour means about the same on every map
        for i,c in enumerate(cs):
            keep=[j for j in np.argsort(-share[:,i]) if share[j,i]>=SHOW] or [int(share[:,i].argmax())]; out[c]=[[int(j),round(float(share[j,i]),2)] for j in keep]
        json.dump(dict(rounds=len(T),same=round(float(np.mean(same)),2),spots=out),open(f'data/roles/{m}.json','w')); print(m,len(T),'rounds, same answer from other starts',np.round(same,2))
        for j in range(5): print('  ',j+1,', '.join(f"{N2.get(f'ct-{cs[i]}',{}).get('name',f'ct-{cs[i]}')} {share[j,i]:.2f}" for i in np.argsort(-J[j]) if share[j,i]>=SHOW))
