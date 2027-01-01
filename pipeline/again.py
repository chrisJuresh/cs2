"""Film again every retake that holds a landed lineup's best take but cannot be matched to its log. Each new film is matched at once and repeated if it does not line up, three times at most.
Usage (from F:/cs2-data, with CS2 open): python code/again.py [list]"""
import glob,json,os,subprocess,sys,time
sys.path.insert(0,'code'); C='data/capture/'; LIM=dict(s=60,m=60,f=100,h=100); E={**os.environ,'PYTHONPATH':'code','PYTHONIOENCODING':'utf8','SAY':'1'}
def run(*a,**e): return subprocess.run([sys.executable,*a],env={**E,**e},capture_output=True,text=True,encoding='utf8',errors='replace')
run('code/results.py'); R=json.load(open(C+'results.json'))
def landed(t): return [i for i,b in R.items() if b['tag']==t and b['miss']<=LIM[i.split('-')[2][0]]]
T=[t for t in sorted(os.path.basename(f)[:-4] for f in glob.glob(C+'*_retry_*.mkv')) if not os.path.exists(C+t+'_t0.json') and os.path.exists(C+t+'_log.json') and landed(t)]
print('to film again:',{t:landed(t) for t in T},flush=True)
if 'list' in sys.argv: sys.exit()
for t in T:
    m,_,kind=t.split('_',2); want=landed(t); state=next((s for s in('shut','gone','away','toward') if kind.startswith(s)),None)
    pad=[i for i,b in R.items() if i.startswith(m+'-') and '_heldrest' in b['tag'] and b['miss']<20 and i not in want][:max(0,4-len(want))]; json.dump({i:99 for i in want+pad},open(C+'again_bad.json','w')); json.dump({'all':want+pad},open(C+'again_list.json','w'))      # a few sure lineups more give the matcher enough jumps
    for k in range(3):
        if 'cs2.exe' not in subprocess.run(['tasklist'],capture_output=True,text=True).stdout: run('code/behind.py','launch')
        for x in('_t0.json','_toasts.json'):
            if os.path.exists(C+t+x): os.remove(C+t+x)
        r=run('code/capture.py',m,'0','999',TAG=t,RETRY='1',DOORS=state,BAD='again_bad') if state else run('code/capture.py',m,TAG=t,RESHOOT='again_list'); open(C+t+'.out','w',encoding='utf8').write(r.stdout+r.stderr); time.sleep(3)
        q=run('-c',f"import sync; sync.cached('{t}')"); ok=os.path.exists(C+t+'_t0.json'); print(time.strftime('%X'),t,(r.stdout.strip().split('\n') or [''])[-1],'|',q.stdout.strip()[-90:],'| matched' if ok else '| does not line up',flush=True)
        if ok: break
print('AGAIN DONE',time.strftime('%X'))
