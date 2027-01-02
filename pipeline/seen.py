"""Collects what contact5.mjs saw into data/contact/<map>_contacts.json and data/contact_rest/<map>_contacts.json, for the rounds in use. Stops if a round was never looked at.
Usage (from the site folder): python code/seen.py [maps]"""
import json,glob,os,sys
for d in('contact','contact_rest'):
    for f in sorted(glob.glob(f'data/{d}/de_*.json')):
        m=os.path.basename(f)[3:-5]
        if sys.argv[1:] and m not in sys.argv[1:]: continue
        S={}
        for g in glob.glob(f'data/seen/{d}/{m}.*.json'): S.update(json.load(open(g)))
        K=[f"{a['map_uid']}|{a['real_round']}" for a in json.load(open(f))]; miss=[k for k in K if k not in S]
        assert not miss,f'{d} {m}: {len(miss)} rounds not looked at, such as {miss[:3]}'
        for g in glob.glob(f'data/{d}/{m}_contacts*.json'): os.remove(g)
        r=[c for k in K for c in S[k]]; json.dump(r,open(f'data/{d}/{m}_contacts.json','w')); print(d,m,'rounds',len(K),'contacts',len(r),flush=True)
