"""Which way each spawn point faces, from the map files, in the order of data/spawns. Usage (from F:/cs2-data): python code/spawnface.py -> data/spawnface.json"""
import subprocess,re,json,os
from concurrent.futures import ThreadPoolExecutor
V='C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/maps/'
def one(m):
    t=subprocess.run([os.path.abspath('vrf/bin/Source2Viewer-CLI.exe'),'-i',f'{V}{m}.vpk','--vpk_filepath',f'maps/{m}/entities/default_ents.vents_c','-b','DATA'],capture_output=True,text=True,errors='replace').stdout; S=json.load(open(f'data/spawns/{m}.json')); A={}
    for b in re.split(r'm_connections',t):
        if not re.search(r'classname = "info_player_(counterterrorist|terrorist)"',b): continue
        p=re.search(r'origin = \[ ([^\]]+)\]',b); a=re.search(r'\bangles = \[ ([^\]]+)\]',b); A[tuple(round(float(x)) for x in p[1].split(','))]=float(a[1].split(',')[1]) if a else None
    return m,{s:[A.get(tuple(round(v) for v in p)) for p in P] for s,P in S.items()}
with ThreadPoolExecutor(5) as ex: r=dict(ex.map(one,[f[:-5] for f in sorted(os.listdir('data/spawns')) if f.startswith('de_')]))
json.dump(r,open('data/spawnface.json','w')); [print(m,v) for m,v in r.items()]
