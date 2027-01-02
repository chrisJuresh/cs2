"""Decide which smokes and fires belong in each position's and lineup's picture and clip. Usage (from F:/cs2-data): python code/always_pick.py  ->  data/always/<map>.json  after always.py and render/seenall.mjs
One belongs there when something of the kind is in view in more than USUAL of the rounds; then the ones most often up together are shown, at most three."""
import json,glob,collections
USUAL,PART,FIRE,LEAST=.5,.2,.4,8          # of the rounds; of the smoke; of the fire, which is low and easily hidden; rounds to go by
def group(v,S):
    w=v['w']; sets=collections.defaultdict(set); G=collections.Counter()
    for k,s in enumerate(S):
        for j in s['on']: sets[j].add(k)
    one=[sum(w[j] for j in s['on']) for s in S]
    for j,x in sets.items(): G[frozenset(k for k in x if one[k]>=.15*sum(w)) or frozenset(x)]+=w[j]
    b=max(G,key=lambda g:sum(x for q,x in G.items() if q>=g)*(1+.5*(len(g)-1))); return [S[k] for k in sorted(b,key=lambda k:-one[k])][:3]
if __name__=='__main__':
    T=collections.Counter(); soaked=[]
    L={l['id']:l for M in json.load(open('data/site3.json')).values() for l in M['lineups']}
    for f in sorted(glob.glob('data/always/*_raw.json')):
        m=f.replace('\\','/').split('/')[-1][:-9]; out={}
        for i,h in json.load(open(f)).items():
            use=[]; why={}
            for part,v in h.items():
                S=[s for s in v['smokes'] if s['seen']>=(PART if s['kind']=='smoke' else FIRE)]; on={j for s in S for j in s['on']}; sh=sum(v['w'][j] for j in on)/sum(v['w'])
                if sh<=USUAL or v['n']<LEAST: continue
                why[part]=round(sh,2)
                for s in group(v,S):
                    if all(s['kind']!=u['kind'] or sum((a-b)**2 for a,b in zip(s['at'],u['at']))**.5>170 for u in use): use.append(dict(kind=s['kind'],at=s['at']))
            l=L.get(i)
            if l and l['type']=='molotov':          # a fire that lands in a smoke goes out: that round looked different
                wet=[u for u in use if u['kind']=='smoke' and sum((a-b)**2 for a,b in zip(u['at'],l['land']))**.5<190]
                if wet: soaked.append(i); use=[u for u in use if u not in wet]
            fires=[u for u in use if u['kind']=='molotov']; use=[u for u in use if u['kind']=='smoke']+[u for u in fires if all(sum((a-b)**2 for a,b in zip(u['at'],s['at']))**.5>190 for s in use if s['kind']=='smoke')]
            if use: out[i]=dict(use=use[:4],why=why); g='pos' if i.startswith('pos') else 'lineup'; T[g]+=1; T[g+' with fire']+=any(u['kind']=='molotov' for u in use); T[g+' aim']+='aim' in why; T[g+' land']+='land' in why; T['drops',len(use[:4])]+=1
        json.dump(out,open(f'data/always/{m}.json','w')); print(m,len(out),end='; ')
    print(); print(dict(T)); print('smoke left out because it would put the fire out',len(soaked),soaked[:40])
