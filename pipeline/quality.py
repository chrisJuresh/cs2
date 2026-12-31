import json
L=json.load(open('data/lineups.json')); P=json.load(open('data/positions.json'))
for k in P:
    ps=P[k]['pos'][:6]; ls=[r for p in ps for r in L[f"{k}|{p['c']}"]]
    uniq={(r['type'],tuple(round(a/30) for a in r['stand']),tuple(round(a/80) for a in r['land'])) for r in ls}
    print(k,'pos',len(P[k]['pos']),'per pos',[len(L[f"{k}|{p['c']}"]) for p in ps],'unique',len(uniq),'median pros',sorted(r['players'] for r in ls)[len(ls)//2] if ls else None)
