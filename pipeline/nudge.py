"""A practised throw that keeps the crosshair still but comes down a little off: try small fixed changes of aim around the mark, keep the closest. Nothing turns during the throw.
Usage (from F:/cs2-data, CS2 open): TAG=x python code/nudge.py <map> <id> [furthest change in degrees]  ->  data/capture/exact.json gets the new aim, exact_use.json the lineup"""
import sys,json,os; sys.path.insert(0,'code')
import time,cs2,capture as C,props
from exactfilm import film
m,i=sys.argv[1:3]; far=float(sys.argv[3]) if len(sys.argv)>3 else .6; E='data/capture/exact.json'; X=json.load(open(E)); l=next(l for l in json.load(open('data/site3.json'))['de_'+m]['lineups'] if l['id']==i); x=X[i]; c=cs2.attach(); log=[]
C.load(c,m,l['side']); q=cs2.record(f'data/capture/{os.environ["TAG"]}.mkv'); time.sleep(1.5); seen={}; best=(9999,0,0); step=.3
def go(a,b):
    global best
    a,b=round(a,2),round(b,2)
    if (a,b) in seen or max(abs(a),abs(b))>far: return
    n=len(log); y=dict(x,pitch=x['pitch']+a,yaw=x['yaw']+b); C.swing(c,dict(l,stand=x['start'],pitch=y['pitch'],yaw=y['yaw']),x['doors']); film(c,l,y,None,None,log); w=log[-1].get('miss') if len(log)>n else None; seen[a,b]=w if w is not None else 9999; print('aim',a,b,'->',w,flush=True)
    if seen[a,b]<best[0]: best=(seen[a,b],a,b)
go(0,0)
for step in(.3,.15,.07):
    for _ in range(3):
        o=best
        for a,b in((1,0),(-1,0),(0,1),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)):
            go(o[1]+a*step,o[2]+b*step)
            if best[0]<=15: break
        if best==o or best[0]<=15: break
    if best[0]<=15: break
cs2.stop(q); print('recorded',len(seen),'aims, best',best)
if best[0]<x['miss']: X=json.load(open(E)); X[i]=dict(x,pitch=round(x['pitch']+best[1],3),yaw=round(x['yaw']+best[2],3),miss=round(best[0])); json.dump(X,open(E,'w'))
if best[0]<=60: p='data/capture/exact_use.json'; json.dump(sorted(set(json.load(open(p)))|{i}),open(p,'w'))
