# Usage: check_spots.py <folder with data/cmds.json and data/pw.txt> de_nuke de_mirage ...  (pw.txt: the -netconpassword of the running game)
"""Teleport to every lineup in the running game; where the exact spot is refused, find the smallest nudge that works."""
import sys,time,socket,re,json,math,os
D=sys.argv[1]+'/data/'; k=socket.create_connection(('127.0.0.1',27590),3); k.settimeout(.02); buf=''; n=0
def s(c): k.sendall(c.encode()+b'\r\n')
def pump(w):
    global buf; e=time.time()+w
    while time.time()<e:
        try: buf+=k.recv(65536).decode('utf8','replace').replace('\0','')
        except (TimeoutError,socket.timeout): pass
def ask(c,lim=2.0):
    """send a command and read until our own echo comes back"""
    global buf,n; n+=1; m=f'OBMARK{n}E'; buf=''; s(c); s('echo '+m); e=time.time()+lim
    while m not in buf and time.time()<e: pump(.01)
    return buf
s('PASS '+open(D+'pw.txt').read().strip()); pump(.4)
CAND=[(0,0)]+[(r*math.cos(a*math.pi/4),r*math.sin(a*math.pi/4)) for r in (.1,.3,.6,1,1.5,2,3,4,6) for a in range(8)]
allm=json.load(open(D+'cmds.json'))
for mp in sys.argv[2:]:
    t0=time.time(); s(f'game_type 0; game_mode 1; map {mp}'); pump(6)
    while time.time()-t0<60:
        o=ask('status',1.5)
        if f'[1: {mp} |' in o and 'Client:  Connected' in o: break
        pump(1)
    pump(3); s('exec practice'); pump(.5); s('jointeam 2 1'); pump(4.5)
    if 'noclip ON' in ask('noclip'): ask('noclip')
    res={}; t1=time.time()
    for l in allm[mp]:
        x,y,z=l['want']; got=None; hit=None
        for dz in (1,3,8,16):
            for dx,dy in CAND:
                if 'into world' not in ask(f'setpos {x+dx:.2f} {y+dy:.2f} {z+dz:.2f}'): hit=(round(x+dx,2),round(y+dy,2),round(z+dz,2)); break
            if hit: break
        if hit:
            pump(.18); m=re.search(r'setpos_exact (\S+) (\S+) (\S+);',ask('getpos_exact')); got=[round(float(v),2) for v in m.groups()] if m else None
        old='into world' in ask('setpos %.1f %.1f %.1f'%tuple(l['p']))
        res[l['id']]=dict(want=[x,y,z],use=hit,rest=got,old_stuck=old)
    json.dump(res,open(D+f'live_{mp}.json','w'))
    ex=[r for r in res.values() if r['use'] and math.dist(r['use'][:2],r['want'][:2])<.02]
    off=[i for i,r in res.items() if not r['rest'] or math.dist(r['rest'][:2],r['want'][:2])>4 or abs(r['rest'][2]-r['want'][2])>6]
    print(mp,len(res),'exact',len(ex),'nudged',sum(bool(r['use']) for r in res.values())-len(ex),'no fit',sum(not r['use'] for r in res.values()),'| old command stuck',sum(r['old_stuck'] for r in res.values()),'| rest elsewhere',off,f'| load {t1-t0:.0f}s test {time.time()-t1:.0f}s',flush=True)
