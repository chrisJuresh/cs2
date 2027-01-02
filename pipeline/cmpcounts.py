"""What a new count changes against the live site. Usage: python code/cmpcounts.py <live data.js> <counted data.js>"""
import json,sys
rd=lambda p:(lambda s:json.loads(s[s.index('=')+1:].rstrip().rstrip(';')))(open(p,encoding='utf8').read())
a,b=rd(sys.argv[1]),rd(sys.argv[2]); R=[]; n=same=buy=0
for m in a['maps']:
    A={l['id']:l for l in a['maps'][m]['lineups']}
    print(m,{k:(a['maps'][m][k],b['maps'][m][k]) for k in a['maps'][m] if k!='sides' and k not in('lineups','spawns') and a['maps'][m][k]!=b['maps'][m].get(k) and len(str(b['maps'][m].get(k)))<60}, 'positions same',a['maps'][m]['sides']==b['maps'][m]['sides'])
    for l in b['maps'][m]['lineups']:
        o=A.get(l['id'])
        if not o: print('  new',l['id'],l['uses'],l['players'],l['buy'].get('full')); continue
        n+=1; same+=o['uses']==l['uses']; buy+=o['buy']==l['buy']
        if o['uses']!=l['uses']: R.append((l['uses']-o['uses'],l['id'],o['uses'],l['uses'],l['players'],l.get('repeat')))
print(n,'lineups, same uses',same,'same buys',buy); R.sort(key=lambda r:r[0]/max(r[2],5)); print(R[:16]); print(R[-10:])
