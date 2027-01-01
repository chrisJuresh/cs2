"""Find recordings that end before their last throw does: the capture stopped while the game went on. Usage (from F:/cs2-data): python code/short.py   lists each, with the lineups whose best take was in the lost part"""
import json,glob,os,subprocess
from concurrent.futures import ThreadPoolExecutor
def dur(v): return float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',v],capture_output=True,text=True).stdout or 0)
def look(f):
    v=f[:-9]+'.mkv'
    if not os.path.exists(v): return
    L=[e for e in json.load(open(f)) if isinstance(e,dict) and e.get('cuts')]
    if not L: return
    a=min(min(e['cuts']) for e in L); b=max(e.get('end') or e.get('t') or max(e['cuts']) for e in L); return os.path.basename(v)[:-4],dur(v),b-a
if __name__=='__main__':
    with ThreadPoolExecutor(4) as ex: R=[r for r in ex.map(look,sorted(glob.glob('data/capture/*_log.json'))) if r]
    B=json.load(open('data/capture/results.json')); print(len(R),'films checked')
    for t,d,s in R:
        if d<s: print(f'{t}: film {d:.0f} s, throws span {s:.0f} s | best take of',[i for i,b in B.items() if b['tag']==t])
