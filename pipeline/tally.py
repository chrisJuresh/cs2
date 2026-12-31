import json,sys,math
t=sys.argv[1];m=sys.argv[2];L={l['id']:l for l in json.load(open('data/site3.json'))['de_'+m]['lineups']};G=json.load(open(f'data/capture/{t}_log.json'))
ok=[e for e in G if e.get('miss') is not None and e['miss']<=60]; print(len(G),'thrown',len(ok),'within 60 units',sum(1 for e in G if e.get('stuck')),'stuck',sum(1 for e in G if 'at' not in e and not e.get('stuck')),'no landing seen')
if G and 'end' in G[-1]: print('seconds each %.1f'%((G[-1]['end']-next(e['aim'] for e in G if 'aim' in e))/len(G)))
for e in G:
    if len(G)<25 or e not in ok: l=L[e['id']]; print(e['id'],l['move'],'J' if l['jump'] else '-','miss',e.get('miss'),'run',bool(e.get('start')),'tries',e.get('tries'))
