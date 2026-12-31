"""Player spawn points from the map files, numbered left to right as written by the map. Usage (from F:/cs2-data): python code/spawns.py"""
import subprocess,re,json,os
from concurrent.futures import ThreadPoolExecutor
V='C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game/csgo/maps/'
os.makedirs('data/spawns',exist_ok=True)
def one(m):
    t=subprocess.run([os.path.abspath('vrf/bin/Source2Viewer-CLI.exe'),'-i',f'{V}{m}.vpk','--vpk_filepath',f'maps/{m}/entities/default_ents.vents_c','-b','DATA'],capture_output=True,text=True,errors='replace').stdout; o={'ct':[],'t':[]}
    for b in re.split(r'm_connections',t):
        c=re.search(r'classname = "info_player_(counterterrorist|terrorist)"',b)
        if not c: continue
        p=re.search(r'origin = \[ ([^\]]+)\]',b); pr=re.search(r'\bpriority = (-?\d+)',b); en=re.search(r'\benabled = (\w+)',b)
        o['ct' if c[1][0]=='c' else 't'].append(([float(x) for x in p[1].split(',')],int(pr[1]) if pr else 0,en[1] if en else 'true'))
    r={}
    for s,v in o.items():
        lo=min(x[1] for x in v if x[2]!='false'); r[s]=[x[0] for x in v if x[1]==lo and x[2]!='false']; print(m,s,'all',len(v),'used in matches',len(r[s]))
    json.dump(r,open(f'data/spawns/{m}.json','w'))
with ThreadPoolExecutor(10) as ex: list(ex.map(one,['de_'+x for x in 'ancient anubis cache dust2 inferno mirage nuke overpass train vertigo'.split()]))
