"""Best game take per lineup over every recording. -> data/capture/results.json {id: tag, miss, ok, start, spot}; a list of misses for the second pass; spots.js if a path is given."""
import json, glob, os, sys, collections
LIM=dict(smoke=60,molotov=60,flash=100,he=100); D=json.load(open('data/site3.json')); T={l['id']:(m[3:],l) for m,M in D.items() for l in M['lineups']}; best={}
for f in sorted(glob.glob('data/capture/*_log.json')):
    tag=os.path.basename(f)[:-9]
    if tag.startswith(('test','pos_')): continue
    J=lambda x: json.load(open(f'data/capture/{tag}_{x}.json')) if os.path.exists(f'data/capture/{tag}_{x}.json') else None
    t0,pop=J('t0'),J('toasts')
    for e in json.load(open(f)):
        if e['id'] not in T or 'aim' not in e: continue
        miss=e.get('miss',9999)
        if pop and any(e['aim']-t0-1.5<p<e['end']-t0+1.5 for p in pop): miss=9998                    # a Steam pop-up is on screen
        o=dict(tag=tag,miss=miss,ok=miss<=LIM[T[e['id']][1]['type']],start=e.get('start'),spot=e['spot'],alt=e.get('alt'),how=e.get('how'))
        if e['id'] not in best or miss<best[e['id']]['miss']: best[e['id']]=o
json.dump(best,open('data/capture/results.json','w')); n=collections.Counter((T[i][0],b['ok']) for i,b in best.items())
for m in dict.fromkeys(k for k,_ in n): print(m,'landed',n[m,True],'missed',n[m,False])
json.dump({i:b['miss'] for i,b in best.items() if not b['ok']},open('data/capture/misses.json','w')); print('to retake because of a pop-up',sum(b['miss']==9998 for b in best.values()))
if len(sys.argv)>1:
    o={i:b['start'] or b['spot'] for i,b in best.items()}
    open(sys.argv[1],'w',encoding='utf8',newline='\n').write('// Teleport spots the game accepted while the clips were recorded: x, y, z of the feet, at the start of the run for moving throws. Made by pipeline/results.py.\nwindow.SPOTS = '+json.dumps(o,separators=(',',':'))+';\n'); print(len(o),'spots')
