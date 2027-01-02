"""Every lineup whose flight passes close to a door or a pane that can break, from the map files: those need doorcheck.py. Usage (from F:/cs2-data): python code/doorfind.py  ->  data/capture/doornear.json {id: [kind, units]}"""
import subprocess,re,json,os,math,collections
from concurrent.futures import ThreadPoolExecutor
import numpy as np
V='C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/maps/'; D=json.load(open('data/site3.json'))
def ents(m):
    t=subprocess.run([os.path.abspath('vrf/bin/Source2Viewer-CLI.exe'),'-i',f'{V}{m}.vpk','--vpk_filepath',f'maps/{m}/entities/default_ents.vents_c','-b','DATA'],capture_output=True,text=True,errors='replace').stdout; O=[]
    for b in re.split(r'm_connections',t):
        k=re.search(r'classname = "(prop_door_rotating\w*|func_breakable\w*|func_door\w*|prop_dynamic\w*|prop_physics\w*)"',b); p=re.search(r'(?m)^\s*origin = \[ ([^\]]+)\]',b)
        if k and p and (not k[1].startswith('prop_d') or 'door' in k[1] or re.search(r'glass|window|pane',b)) and (not k[1].startswith('prop_phys') or re.search(r'glass|window',b)):
            a=re.search(r'(?m)^\s*angles = \[ ([^\]]+)\]',b); mo=re.search(r'\bmodel = (?:resource_name:)?"([^"]+)"',b); O.append((k[1],[float(x) for x in p[1].split(',')],float(a[1].split(',')[1]) if a else 0,mo[1] if mo else ''))
    return m,O
with ThreadPoolExecutor(3) as ex: E=dict(ex.map(ents,D))
out={}; RAW=json.load(open('data/capture/rawthrows.json'))
for m,O in E.items():
    print(m,collections.Counter(k for k,*_ in O),sorted({os.path.basename(x) for *_,x in O})[:6])
    for l in D[m]['lineups']:
        p=np.array(l['path'],float).reshape(-1,3); P=np.concatenate([a+(b-a)*np.linspace(0,1,max(2,int(np.linalg.norm(b-a)/12)))[:,None] for a,b in zip(p,p[1:])]); best=None
        for k,o,y,_ in O:
            if k.startswith('prop_door'): a=math.radians(y); C=[(o[0]-math.sin(a)*s*w,o[1]+math.cos(a)*s*w) for s in(1,-1) for w in(0,28,56)]          # hinge at the origin: either way from it
            else: C=[(o[0],o[1])]
            z=P[:,2]-o[2]; ok=(z>-70)&(z<130)
            if ok.any():
                d=min(float(np.hypot(P[ok][:,0]-x,P[ok][:,1]-v).min()) for x,v in C)
                if best is None or d<best[1]: best=(k,round(d),o,y)
        if best and best[1]<80: out[l['id']]=best
json.dump(out,open('data/capture/doornear.json','w')); S=json.load(open('data/capture/doorstate.json')); print('near',len(out),collections.Counter(i.split('-')[0] for i in out)); print('checked and door mattered, but not found:',[i for i,s in S.items() if (s['shut'] or 9999)>95 and i not in out])
