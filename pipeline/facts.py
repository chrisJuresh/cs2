import json
s=json.load(open('data/site.json'))
for k,M in s['maps'].items():
    o=dict(map=k,positions={},lineups=[])
    for sd in('ct','t'):
        for i,p in enumerate(M['sides'][sd]['pos']): o['positions'][f'{sd}-{i+1}']=dict(xyz=[p['x'],p['y'],p['z']],game_zone=p['place'],rounds_used=f"{p['pick']:.0%}",lineups=[q['id'] for q in p['lineups']])
    tm={}
    for sd in('ct','t'):
        for p in M['sides'][sd]['pos']:
            for q in p['lineups']: tm.setdefault(q['id'],[]).append(round(q['t']))
    for l in M['lineups']:
        if l['id'] in tm: o['lineups'].append(dict(id=l['id'],type=l['type'],stand=[round(a) for a in (l['runup'] or l['stand'])],stand_zone=l['stand_place'],land=[round(a) for a in l['land']],land_zone=l['land_place'],jump=l['jump'],move=l['move'],dir=l.get('dir'),crouch=l['crouch'],click=l['btn'],seconds_into_round=sorted(tm[l['id']])))
    json.dump(o,open(f'data/facts/{k[3:]}.json','w'),indent=0)
