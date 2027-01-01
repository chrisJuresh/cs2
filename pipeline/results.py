"""Best game take per lineup over every recording. -> data/capture/results.json {id: tag, miss, ok, start, spot}; a list of misses for the second pass; spots.js if a path is given."""
import json, glob, os, sys, collections
LIM=dict(smoke=60,molotov=60,flash=100,he=100); D=json.load(open('data/site3.json')); T={l['id']:(m[3:],l) for m,M in D.items() for l in M['lineups']}; best={}; LANDS=collections.defaultdict(set)          # every state of the doors a lineup has landed with
REDO={i for v in json.load(open('data/capture/reshoot.json')).values() for i in v} if os.path.exists('data/capture/reshoot.json') else set()          # clips whose landing camera was blocked: the new take wins
PROPS={i for g in glob.glob('data/always/*.json') if not g.endswith('_raw.json') for i in json.load(open(g))}          # a smoke or fire is usually in view: a take that has it wins
ROUGH=json.load(open('data/capture/rough_takes.json')) if os.path.exists('data/capture/rough_takes.json') else {}          # id: {recording: how many uneven frames its clip had}, so the smoothest take that lands wins
for f in sorted(glob.glob('data/capture/*_log.json')):
    tag=os.path.basename(f)[:-9]
    if tag.startswith(('test','pos_')) or '_view' in tag: continue
    J=lambda x: json.load(open(f'data/capture/{tag}_{x}.json')) if os.path.exists(f'data/capture/{tag}_{x}.json') else None
    t0,pop=J('t0'),J('toasts')
    for e in json.load(open(f)):
        if e['id'] not in T or 'aim' not in e: continue
        miss=e.get('miss',9999)
        if pop and any(e['aim']-t0-1.5<p<e['end']-t0+1.5 for p in pop): miss=9998                    # a Steam pop-up is on screen
        o=dict(tag=tag,miss=miss,ok=miss<=LIM[T[e['id']][1]['type']],start=e.get('start'),spot=e['spot'],alt=e.get('alt'),how=e.get('how'),doors=e.get('doors') or 'shut',turned=bool(e.get('start')) and not e.get('held'),props=e.get('props',0))
        if o['ok']: LANDS[e['id']].add(o['doors'])
        rank=lambda o:(not o['ok'],e['id'] in PROPS and not o['props'],e['id'] in REDO and '_held' not in o['tag'],o['turned'],{'shut':0,'gone':2}.get(o['doors'],1),ROUGH.get(e['id'],{}).get(o['tag'],0),o['miss'])          # landed first, then with its usual smoke, then the crosshair on the mark for the whole run, then the closest
        if e['id'] not in best or rank(o)<rank(best[e['id']]): best[e['id']]=o
for i,s in LANDS.items(): best[i]['lands']=sorted(s)
f=open('data/capture/results.json.new','w'); json.dump(best,f); f.close(); os.replace('data/capture/results.json.new','data/capture/results.json'); n=collections.Counter((T[i][0],b['ok']) for i,b in best.items())
for m in dict.fromkeys(k for k,_ in n): print(m,'landed',n[m,True],'missed',n[m,False])
json.dump({i:b['miss'] for i,b in best.items() if not b['ok']},open('data/capture/misses.json','w')); print('to retake because of a pop-up',sum(b['miss']==9998 for b in best.values()))
if len(sys.argv)>1:
    o={i:b['start'] or b['spot'] for i,b in best.items()}
    open(sys.argv[1],'w',encoding='utf8',newline='\n').write('// Teleport spots the game accepted while the clips were recorded: x, y, z of the feet, at the start of the run for moving throws. Made by pipeline/results.py.\nwindow.SPOTS = '+json.dumps(o,separators=(',',':'))+';\n'); print(len(o),'spots')
