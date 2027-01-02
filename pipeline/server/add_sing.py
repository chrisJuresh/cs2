"""Puts the unpacked Singapore Major demos on the reader's list. Usage on the server: python3 add_sing.py"""
import json,glob,os
S='Malekbennabi3/CS2_MAJOR'; L=json.load(open('fetch_list.json')); had={o['path'] for o in L}; keys=set(L[0]); n=0
for f in sorted(glob.glob('/mnt/bay6/cs2-data/dem/Malekbennabi3/*/*.dem')):
    p='/'.join(f.split('/')[-2:]); l='dem/Malekbennabi3/'+p.replace('/','__'); os.makedirs(os.path.dirname(l),exist_ok=True)
    if not os.path.lexists(l): os.symlink(f,l)
    if p not in had: L.append({**{k:None for k in keys},**dict(src=S,path=p,mid=None,event='PGL Major Singapore 2026',stars=5,size=os.path.getsize(f))}); n+=1
json.dump(L,open('fetch_list.json.new','w')); os.replace('fetch_list.json.new','fetch_list.json'); print('added',n,'of',len(L))
