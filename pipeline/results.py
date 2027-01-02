"""Best game take per lineup over every recording. -> data/capture/results.json {id: tag, miss, ok, start, spot}; a list of misses for the second pass; spots.js if a path is given."""
import math,json, glob, os, sys, collections
LIM=dict(smoke=60,molotov=60,flash=100,he=100); D=json.load(open('data/site3.json')); T={l['id']:(m[3:],l) for m,M in D.items() for l in M['lineups']}; best={}; LANDS=collections.defaultdict(set)          # every state of the doors a lineup has landed with
LIKED=json.load(open('data/capture/liked.json')) if os.path.exists('data/capture/liked.json') else {}          # takes a person looked at and passed although they land further off: id -> how far off
REDO={i for v in json.load(open('data/capture/reshoot.json')).values() for i in v} if os.path.exists('data/capture/reshoot.json') else set()          # clips whose landing camera was blocked: the new take wins
PROPS={i:x['why'] for g in glob.glob('data/always/*.json') if not g.endswith('_raw.json') for i,x in json.load(open(g)).items()}; plain={}
sys.path.insert(0,'code'); from doorintro import needs
NEED={i:w for i,s in (json.load(open('data/capture/doorstate.json')) if os.path.exists('data/capture/doorstate.json') else {}).items() if i in T and (w:=needs(s,T[i][1]['type'])) in('open','away','toward')}          # needs a door open or glass broken: the clip comes from a take with it really that way, not one with the door taken out
AS={'away':['away'],'toward':['toward'],'open':['away','open','toward']}
FROMSPAWN={p['id'] for p in json.load(open('next/spawn/plan.json'))} if os.path.exists('next/spawn/plan.json') else set()          # thrown by running straight from your own spawn: a clip that starts there wins over one that starts partway
EXACT=set(json.load(open('data/capture/exact_use.json'))) if os.path.exists('data/capture/exact_use.json') else set()          # lineups whose older takes were thrown with the wrong stance, a turn at the end, or missed
ROUGH=json.load(open('data/capture/rough_takes.json')) if os.path.exists('data/capture/rough_takes.json') else {}          # id: {recording: how many uneven frames its clip had}, so the smoothest take that lands wins
for f in sorted(x for x in glob.glob('data/capture/*_log.json') if not os.path.basename(x).startswith('block_')):
    tag=os.path.basename(f)[:-9]
    if tag.startswith(('test','pos_')) or '_view' in tag or '_door' in tag and not tag.endswith(('_doorcheck','_doorsweep','_dooragain')) or '_glass' in tag: continue
    J=lambda x: json.load(open(f'data/capture/{tag}_{x}.json')) if os.path.exists(f'data/capture/{tag}_{x}.json') else None
    t0,pop=J('t0'),J('toasts')
    for e in json.load(open(f)):
        if e['id'] not in T or 'aim' not in e: continue
        if tag.endswith(('_doorsweep','_dooragain')) and e.get('doors') not in AS.get(NEED.get(e['id']),[]): continue
        miss=e.get('miss',9999)
        if e.get('alt') is None and e.get('at') and miss<9000: miss=round(math.dist(e['at'],T[e['id']][1]['land']))          # measured against today's landing spot: a lineup can be given a more typical throw after it was filmed
        if pop and any(e['aim']-t0-1.5<p<e['end']-t0+1.5 for p in pop): miss=9998                    # a Steam pop-up is on screen
        o=dict(tag=tag,miss=miss,ok=miss<=max(LIM[T[e['id']][1]['type']],LIKED.get(e['id'],0)),start=e.get('start'),spot=e['spot'],alt=e.get('alt'),how=e.get('how'),doors=e.get('doors') or 'shut',turned=bool(e.get('start')) and not e.get('held'),props=min(1,e.get('props',0)) if tag=='mirage_retry_props' else e.get('props',0))          # in that recording only the first smoke was ever dropped
        if o['ok']: LANDS[e['id']].add(o['doors'])
        rank=lambda o:(not o['ok'],(AS[NEED[e['id']]].index(o['doors']) if o['doors'] in AS[NEED[e['id']]] else 9) if e['id'] in NEED else 0,e['id'] in FROMSPAWN and '_fromspawn' not in o['tag'],e['id'] in EXACT and o['alt']!='x',-o['props'] if e['id'] in PROPS else 0,e['id'] in REDO and '_held' not in o['tag'],o['turned'],{'shut':0,'gone':2}.get(o['doors'],1),ROUGH.get(e['id'],{}).get(o['tag'],0),o['miss'])          # landed first, then thrown the way the pro really moved (exact.py), then with its usual smoke, then the crosshair on the mark for the whole run, then the closest
        if e['id'] in PROPS and 'aim' not in PROPS[e['id']] and not o['props'] and o['ok'] and (e['id'] not in plain or rank(o)<rank(plain[e['id']])): plain[e['id']]=o          # the smoke is usually there only once it lands: the aim picture stays clear (aimback.py)
        if e['id'] not in best or rank(o)<rank(best[e['id']]): best[e['id']]=o
for i,s in LANDS.items(): best[i]['lands']=sorted(s)
f=open('data/capture/results.json.new','w'); json.dump(best,f); f.close(); os.replace('data/capture/results.json.new','data/capture/results.json'); n=collections.Counter((T[i][0],b['ok']) for i,b in best.items())
for m in dict.fromkeys(k for k,_ in n): print(m,'landed',n[m,True],'missed',n[m,False])
json.dump({i:o for i,o in plain.items() if best[i]['props']},open('data/capture/plain.json','w'))
json.dump({i:b['miss'] for i,b in best.items() if not b['ok']},open('data/capture/misses.json','w')); print('to retake because of a pop-up',sum(b['miss']==9998 for b in best.values()))
if len(sys.argv)>1:
    o={i:b['start'] or b['spot'] for i,b in best.items()}
    open(sys.argv[1],'w',encoding='utf8',newline='\n').write('// Teleport spots the game accepted while the clips were recorded: x, y, z of the feet, at the start of the run for moving throws. Made by pipeline/results.py.\nwindow.SPOTS = '+json.dumps(o,separators=(',',':'))+';\n'); print(len(o),'spots')
