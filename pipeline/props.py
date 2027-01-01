"""Put the smokes and fires that are usually there in place before a picture or clip. Each is dropped straight down where the pros' ones land.
list: [{'kind': 'smoke' or 'molotov', 'at': [x, y, z]}] from data/always/<map>.json (always_pick.py)"""
import time,json,os,re,math
SIDE='t'          # set by capture.team, for handing out new grenades
FULL=dict(smoke=4.2,molotov=1.6)          # seconds from the drop until it has filled out
def wanted(m,only=None):
    """only='aim': just the ones usually up when the throw is made, not only when it lands"""
    f=f'data/always/{m}.json'; return {i:x['use'] for i,x in json.load(open(f)).items() if not only or only in x['why']} if os.environ.get('PROPS') and os.path.exists(f) else {}
def drop(c,items,flying=False):
    """fly to each place and let one go there, fires last. Returns when they are all full, as a time"""
    from capture import noclip,place,arm,SLOT
    if not items: return 0
    c('inferno_flame_lifetime 30; inferno_flame_lifetime_incendiary 30; r_drawviewmodel 0; god 1; sv_regeneration_force_on 1'); ready=0; todo=sorted(items,key=lambda s:s['kind']!='smoke')
    if not flying: noclip(c,True)
    for k in range(3):
      with c.lock: mark=time.time()
      for s in todo:
        c(SLOT[s['kind']]); time.sleep(1.1)          # every time: after a throw the game goes back to the gun
        x,y,z=s['at']; place(c,[x,y,z+(40 if s['kind']=='molotov' else 2)],89,0); time.sleep(.2); c('+attack2'); time.sleep(.4); c('-attack2'); let=time.time(); ready=max(ready,time.time()+FULL[s['kind']]); time.sleep(.25)
        if s['kind']!='smoke': place(c,[x,y,z+500],89,0)          # out of the fire: a few in a row kill
        if s is not todo[-1]: time.sleep(.65)
      end=time.time()+2.6          # the server says where each one went off
      while True:
        got=[tuple(map(float,q)) for t,l in list(c.buf) if t>=mark for q in re.findall(r'threw (?:smokegrenade|molotov|incgrenade|inferno)\w* \[(-?\d+) (-?\d+) (-?\d+)\]',l)]; left=[s for s in todo if not any(math.dist(s['at'][:2],q[:2])<120 for q in got)]
        if not left or time.time()>end: break
        time.sleep(.05)
      if not left: break
      todo=left; print('dropped again',[s['kind'] for s in left],flush=True); arm(c,SIDE)
    else: print('NOT THERE',[(s['kind'],s['at']) for s in left],flush=True)
    time.sleep(max(0,let+1.1-time.time()))          # the switch back to the gun comes late, and would undo the next slot key
    if not flying: noclip(c,False)
    c('r_drawviewmodel 1'); return ready
def wait(t): time.sleep(max(0,t-time.time()))
