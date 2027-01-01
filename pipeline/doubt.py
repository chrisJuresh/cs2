"""Rank the settled clips by how doubtful they look, for a person to check. Leaves out clips that are going to be recorded again.
-> data/capture/doubt.json [{id, score, why: [...]}]. Usage (from F:/cs2-data, after results.py): python code/doubt.py"""
import json,os,collections
D=json.load(open('data/site3.json')); R=json.load(open('data/capture/results.json')); LIM=dict(smoke=60,molotov=60,flash=100,he=100); wait=set(); out=[]
for h in('held1','held2','held3'):
    for i in json.load(open(f'data/capture/{h}.json'))['all']:
        if not os.path.exists(f"data/capture/{i.split('-')[0]}_retry_{h}.done"): wait.add(i)
for M in D.values():
    for l in M['lineups']:
        b=R[l['id']]; how=b.get('how') or {}
        if not b['ok'] or l['id'] in wait or l['id'] in('ancient-ct-m025','ancient-t-s220'): continue          # those two: the pro ran 22 degrees off the aim, known to turn
        why=[]; r=b['miss']/LIM[l['type']]
        def add(p,t):
            why.append((p,t))
        if r>.5: add(r*4,f"Landed {b['miss']} units from the pros' spot"+(', close to my limit of ' if r>.7 else '; my limit is ')+str(LIM[l['type']]))
        elif b['miss']>2*l['spread'] and b['miss']>25: add(2,f"Landed {b['miss']} units off, though the pros' own throws land within {l['spread']:.0f} of each other")
        if '_open0' in b['tag']: add(2.5,"New today: it first landed with every door open and all glass broken")
        if b.get('turned') and l['id'] in('ancient-ct-m025','ancient-t-s220'): add(4,'The view still turns as the grenade is thrown')
        if how and (how['jump'],how['move'])!=(l['jump'],l['move']): add(1.5,'I corrected how to throw it'+(': the match data said jump throw' if l['jump'] and not how['jump'] else ', which the match data had wrong'))
        if l['spread']>60: add(1.5+l['spread']/100,f"The pros' own throws land up to {l['spread']:.0f} units apart, so it may be two different lineups")
        if l['players']<=3: add(1.2,f"Only {l['players']} pros threw it")
        if why: out.append(dict(id=l['id'],score=round(sum(p for p,_ in why),2),why=[t for p,t in sorted(why,reverse=True)]))
out.sort(key=lambda o:-o['score']); json.dump(out,open('data/capture/doubt.json','w'),indent=1)
print(len(out),'with any doubt;',sum(o['score']>=2.4 for o in out),'at 2.4 or more',collections.Counter(o['id'].split('-')[0] for o in out[:60]))
for o in out[:12]: print(o)
