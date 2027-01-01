"""Lineups from heldrest.json that no heldrest recording reached, because the connection dropped. Prints one line per map: map id,id,...   Usage (from F:/cs2-data): python code/gaps.py"""
import json,glob,collections
H=sorted({i for v in json.load(open('data/capture/heldrest.json')).values() for i in v}); got={e['id'] for f in glob.glob('data/capture/*_retry_heldrest*_log.json') for e in json.load(open(f)) if 'aim' in e}
G=collections.defaultdict(list)
for i in H:
    if i not in got: G[i.split('-')[0]].append(i)
for m,I in G.items(): print(m,','.join(I))
