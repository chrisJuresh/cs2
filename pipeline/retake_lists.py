"""Lists for the retakes, from the measured clips and the best takes so far. Usage (from F:/cs2-data): python code/retake_lists.py
-> heldrough.json (clips that play unevenly) + rough_takes.json (which take that was), shutmiss.json (landed only with the turn at the throw, or a held take missed), nodoor.json (never landed)"""
import json,glob,os
B=json.load(open('data/capture/results.json')); H={i for v in json.load(open('data/capture/heldrest.json')).values() for i in v}; U={}
for f in sorted(glob.glob('check/even_*.txt'),key=os.path.getmtime):                # newest measurement of each clip counts
    for l in open(f,encoding='utf8'):
        p=l.split()
        if len(p)==4 and p[0] in B and p[1].isdigit(): U[p[0]]=int(p[2]),int(p[1]),int(p[3])
rough=sorted(i for i,(u,n,r) in U.items() if (u>=3 or r>=3) and B[i]['ok']); w=lambda n,x: json.dump(x,open(f'data/capture/{n}.json','w'))
old=json.load(open('data/capture/rough_takes.json')) if os.path.exists('data/capture/rough_takes.json') else {}
w('heldrough',dict(all=rough)); old={i:t if isinstance(t,dict) else {t:3} for i,t in old.items()}
for i in rough: old.setdefault(i,{})[B[i]['tag']]=sum(U[i][::2])          # uneven and repeated frames of that take
w('rough_takes',old)
shut={i:B[i]['miss'] for i in sorted(H) if i in B and B[i]['ok'] and B[i]['turned']}; gone={i:b['miss'] for i,b in sorted(B.items()) if not b['ok']}; shut.update({i:9999 for i,b in sorted(B.items()) if b['ok'] and b['doors']=='open'}); w('shutmiss',shut)          # landed with everything open: does it land shut too?
w('nodoor',gone)
print('rough',len(rough),'| turned',len(shut),'| never landed',len(gone),'| measured',len(U))
