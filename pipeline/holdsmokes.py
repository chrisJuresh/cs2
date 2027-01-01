"""Decide which smokes belong in each dot's picture. Usage (from F:/cs2-data): python code/holdsmokes.py [maps]  ->  data/holdviews/<map>.json, after holdviews.py and render/smokesight.mjs
A smoke counts when a fifth of it can be seen past the walls. When some smoke is in view at least USUAL of the time the view is held, the picture shows the smokes most often up together."""
import json,glob,os,sys,collections
USUAL,PART=.6,.2
for f in sorted(glob.glob('data/holdviews/*_raw.json')):
    m=os.path.basename(f)[:-9]
    if sys.argv[1:] and m not in sys.argv[1:]: continue
    D=json.load(open(f)); out={}
    for i,h in D.items():
        V=[]
        for v in h['views']:
            S=[s for s in v['smokes'] if s['seen']>=PART]; sets=collections.defaultdict(set); w=v['w']; tot=sum(w)
            for k,s in enumerate(S):
                for j in s['on']: sets[j].add(k)
            anyv=sum(w[j] for j in sets)/tot; one=[sum(w[j] for j in s['on'])/tot for s in S]; groups=collections.Counter()
            for j,x in sets.items(): groups[frozenset(k for k in x if one[k]>=.1) or frozenset(x)]+=w[j]
            best=max(groups,key=lambda g:sum(x for q,x in groups.items() if q>=g)*(1+.5*(len(g)-1))) if groups else []          # a pair beats a single when it is up together in two thirds of those moments
            V.append(dict(me=v['me'],share=v['share'],rounds=v['rounds'],smoke=round(anyv,3),smokes=[S[k]['at'] for k in sorted(best,key=lambda k:-one[k])][:3] if anyv>=USUAL else []))
        out[i]=dict(rounds=h['rounds'],views=V)
    json.dump(out,open(f'data/holdviews/{m}.json','w')); A=[v for h in out.values() for v in h['views']]; print(m,len(out),'dots',len(A),'views, smoke nearly always in',sum(bool(v['smokes']) for v in A),'| close:',sorted(round(v['smoke'],2) for v in A if .6<=v['smoke']<.85),flush=True)
