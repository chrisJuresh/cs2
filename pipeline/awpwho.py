"""Which player colours have the AWP at each CT spot, so that the rifle on the map can sit on the right one.
Usage (from F:/cs2-data): python code/awpwho.py [maps]  ->  data/awpwho.json, after roles.py --colours and kits.py. Run it again whenever roles.py has run: the colours can change.
It gives every round's five CTs the same jobs as roles.py, checks that they are the published ones, and adds up the time each colour spends on each spot with an AWP in hand.
For each spot: [colour, share of the AWP time there, share of all time there], most first, for every colour with SHOW of the AWP time or more."""
import sys; sys.path.insert(0,'code')
from roles import *
OUT='data/awpwho.json' if not os.environ.get('OUT') else os.environ['OUT']
def who_has(m,A,S,O,over):
    meta=meta_('contact',m); B,dec=load(m,meta,over); cs=[p['c'] for p in S[m]['ct']['buys']['full']['pos']]; where={p['c']:p for p in O[f'{m}|ct']['pos']+S[m]['ct']['extra']}; T=times(B,dec,[where[c] for c in cs])
    ix={}; game=np.array([[ix.setdefault((a['map_uid'],s),len(ix)) for s in a['ids'][:5]] for a in meta]); who=max((fit(T/np.maximum(1,T.sum(2,keepdims=True)),game,s) for s in range(STARTS)),key=lambda f:f[0])[1]
    here=np.stack([(T*(who==j)[:,:,None]).sum((0,1)) for j in range(5)]); here=here/np.maximum(1,here.sum(0)); live=json.load(open(f'data/roles/{m}.json'))['spots']; L=np.full((5,len(cs)),np.nan)
    for i,c in enumerate(cs):
        for j,s in live[str(c)]: L[j,i]=s
    a,b=lsa([[np.nansum(np.abs(here[x]-L[y]))-np.isfinite(L[y]).sum() for y in range(5)] for x in range(5)]); colour=dict(zip(a.tolist(),b.tolist())); off=max(float(np.nanmax(np.abs(here[x]-L[y]))) for x,y in colour.items() if np.isfinite(L[y]).any())
    assert off<.011,f'{m}: not the published colours, {off:.3f} off. Run roles.py {m} and roles.py --colours again'
    keys=list({q['key'] for q in meta}); K={(k,int(r),str(s)) for f in sorted(glob.glob('data/kits/*.parquet')) for k,r,s in pl.scan_parquet(f).filter(pl.col('key').is_in(keys)&(pl.col('kind')=='awp')).select('key','rn','steamid').collect().iter_rows()}
    awp=np.array([[(q['key'],int(q['rn']),str(s)) in K for s in q['ids'][:5]] for q in meta]); out={}
    for i,c in enumerate(cs):
        w=np.array([(T[:,:,i]*awp*(who==j)).sum() for j in range(5)]); n=w.sum()
        if n: w=w/n; out[c]=[[colour[j],round(float(w[j]),3),round(float(here[j,i]),2)] for j in np.argsort(-w).tolist() if w[j]>=SHOW] or [[colour[int(w.argmax())],round(float(w.max()),3),round(float(here[w.argmax(),i]),2)]]
    return out,len(meta),off
if __name__=='__main__':
    A=rounds(); S=json.load(open('data/buys.json')); O=json.load(open('data/positions2.json')); done=json.load(open(OUT)) if os.path.exists(OUT) else {}
    over={(u,r):max(0,int((min(p or e,e)-f)/32)) for u,r,p,e,f in A.select('map_uid','real_round','bomb_plant','end','freeze_end').iter_rows()}
    for m in sys.argv[1:] or sorted(S): done[m],n,off=who_has(m,A,S,O,over); print(m,n,'rounds, colours within',round(off,3),flush=True)
    json.dump(done,open(OUT,'w'))
