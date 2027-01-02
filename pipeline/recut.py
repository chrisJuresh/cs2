"""Cut every lineup's best take again (after a change to cut.py, or new recordings). Leaves out clips still waiting to be recorded again, and skips what is already cut.
Usage (from F:/cs2-data): python code/recut.py <site folder> [workers] [limit]"""
import sys,json,os,glob,collections,time; sys.path.insert(0,'code')
from concurrent.futures import ThreadPoolExecutor
import cut,sync
out=sys.argv[1]; w=int(os.environ.get('WORKERS') or (open('data/capture/WORKERS').read() if os.path.exists('data/capture/WORKERS') else sys.argv[2] if len(sys.argv)>2 else 2)); limit=int(sys.argv[3]) if len(sys.argv)>3 else 10**9
best=json.load(open('data/capture/results.json')); state=f'data/capture/recut_{os.path.basename(out)}.json'; done=json.load(open(state)) if os.path.exists(state) else {}
wait=set()
for h in('held1','held2','held3','held4'):
    for i in json.load(open(f'data/capture/{h}.json'))['all']:
        if not os.path.exists(f"data/capture/{i.split('-')[0]}_retry_{h}.done"): wait.add(i)
key=lambda b:[b['tag'],b['alt'],b['miss']]; G=collections.defaultdict(list)
for i,b in best.items():
    if i in wait or i in ('cache-ct-m047','nuke-ct-m026') or done.get(i)==key(b): continue          # those two are cut by blockcut.py
    if os.environ.get('IDS') and i not in os.environ['IDS'].split(','): continue
    G[b['tag']].append(i)
print('to cut',sum(map(len,G.values())),'| waiting for a new recording',len(wait),'| done before',len(done),flush=True); n=0; t=time.time()
for tag,ids in sorted(G.items()):
    if n>=limit: break
    m=tag.split('_')[0]; src=f'data/capture/{tag}.mkv'; L={}
    try: t0=sync.cached(tag)
    except (ValueError,AssertionError) as x: print('SKIPPED',tag,'for now:','still recording' if isinstance(x,ValueError) else x,flush=True); continue
    for d in('img','clips'): os.makedirs(f'{out}/{d}/{m}',exist_ok=True)
    for e in json.load(open(f'data/capture/{tag}_log.json')):
        b=best.get(e['id'])
        if e['id'] in ids and 'aim' in e and e.get('alt')==b.get('alt') and (e.get('miss',9999)==b['miss'] or b['miss']>=9998) and ('_doorcheck' not in tag or e.get('doors')==b.get('doors')): L[e['id']]=e
    cut.GOOD.update({i:best[i]['ok'] for i in L}); E=list(L.values())[:limit-n]
    with ThreadPoolExecutor(w) as ex:
        for i,a,b,err in ex.map(cut.cut,[(e,t0,src,out,m) for e in E]):
            if err or (cut.GOOD[i] and not b): print('FAILED',i,err,flush=True)
            else: done[i]=key(best[i])
    n+=len(E); json.dump(done,open(state,'w')); print(tag,len(E),'of',len(ids),f'{time.time()-t:.0f}s',flush=True)
print('RECUT DONE',n)
