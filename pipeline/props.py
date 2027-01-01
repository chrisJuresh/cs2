"""Put the smokes and fires that are usually there in place before a picture or clip. Each is dropped straight down where the pros' ones land.
list: [{'kind': 'smoke' or 'molotov', 'at': [x, y, z]}] from data/always/<map>.json (always_pick.py)"""
import time,json,os
FULL=dict(smoke=4.2,molotov=1.6)          # seconds from the drop until it has filled out
def wanted(m):
    f=f'data/always/{m}.json'; return {i:x['use'] for i,x in json.load(open(f)).items()} if os.environ.get('PROPS') and os.path.exists(f) else {}
def drop(c,items,flying=False):
    """fly to each place and let one go there, fires last. Returns when they are all full, as a time"""
    from capture import noclip,place,SLOT
    if not items: return 0
    c('inferno_flame_lifetime 30; inferno_flame_lifetime_incendiary 30; r_drawviewmodel 0'); ready=0; was=None
    if not flying: noclip(c,True)
    for s in sorted(items,key=lambda s:s['kind']!='smoke'):
        if s['kind']!=was: c(SLOT[s['kind']]); was=s['kind']; time.sleep(1.1)
        x,y,z=s['at']; place(c,[x,y,z+(40 if s['kind']=='molotov' else 2)],89,0); time.sleep(.2); c('+attack2'); time.sleep(.4); c('-attack2'); ready=max(ready,time.time()+FULL[s['kind']]); time.sleep(.9 if s is not items[-1] else .25)
    if not flying: noclip(c,False)
    c('r_drawviewmodel 1'); return ready
def wait(t): time.sleep(max(0,t-time.time()))
