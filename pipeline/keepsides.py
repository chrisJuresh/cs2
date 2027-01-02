"""Put this build's lineups into the site's data and leave its positions, dots and counts exactly as they are live: other chats publish those.
Usage: python keepsides.py <built data.js> <live data.js> <out data.js> [media address]"""
import json,sys
rd=lambda p:(lambda s:json.loads(s[s.index('=')+1:].rstrip().rstrip(';')))(open(p,encoding='utf8').read())
new,live=rd(sys.argv[1]),rd(sys.argv[2]); gone=0
def clean(o,ids):
    """links from a position to a lineup that is no longer published"""
    global gone
    if isinstance(o,dict):
        for k,v in o.items():
            if k=='lineups' and isinstance(v,list): n=len(v); o[k]=[q for q in v if (q['id'] if isinstance(q,dict) else q) in ids]; gone+=n-len(o[k])
            else: clean(v,ids)
    elif isinstance(o,list): [clean(v,ids) for v in o]
for mk,M in live['maps'].items():
    N=new['maps'][mk]; ids={l['id'] for l in N['lineups']}; old={l['id'] for l in M['lineups']}
    for k in N:
        if k not in('sides','first','last'): M[k]=N[k]
    clean(M['sides'],ids); print(mk,len(old),'->',len(ids),'new',sorted(ids-old),'gone',sorted(old-ids))
live['totals'].update({k:new['totals'][k] for k in('lineups','tested')})
if len(sys.argv)>4: live['media']=sys.argv[4]
open(sys.argv[3],'w',encoding='utf8',newline='\n').write('window.OPENING_BOOK='+json.dumps(live,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+';\n'); print('links dropped',gone)
