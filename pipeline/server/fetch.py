"""Downloads the demos in fetch_list.json from Hugging Face, six at a time, checking size and SHA-256. Resumes; run again after a stop.
They land on the SSD (fast/), where trim.py reads them; then one thread moves them to the big disk (dem/). One hard disk cannot take downloads and feed the readers at once.
Usage: python3 fetch.py   (on the server, in /mnt/bay5/cs2-data)"""
import glob,threading,json,os,hashlib,subprocess,time,shutil,urllib.parse
from concurrent.futures import ThreadPoolExecutor
L=json.load(open('fetch_list.json')); KEEP=1.5e12; FULL=45e9; FREE=55e9      # always leave this much of the disk free
def path(o): return 'dem/'+o['src'].split('/')[0]+'/'+o['path'].replace('/','__')
def quiet():      # the server's own rule: nothing heavy between 02:50 and 04:30
    t=time.localtime(); m=t.tm_hour*60+t.tm_min; return 165<=m<275
def fast(o): return 'fast/'+path(o)[4:].replace('/','@')
def one(o):
    p=fast(o)
    if os.path.exists(p) or os.path.exists(path(o)): return 'had'
    while quiet() or sum(os.path.getsize(f) for f in glob.glob('fast/*') if os.path.exists(f))>FULL or shutil.disk_usage('fast').free<FREE: time.sleep(3)      # the readers are behind
    if shutil.disk_usage('.').free-o['size']<KEEP: return 'FULL'
    url=f"https://huggingface.co/datasets/{o['src']}/resolve/main/"+urllib.parse.quote(o['path']); t=p+'.part'
    for go in range(5):
        subprocess.run(['curl','-sSL','--fail','--retry','5','--retry-delay','15','-C','-','-o',t,url],stderr=subprocess.DEVNULL)
        if os.path.exists(t) and os.path.getsize(t)==o['size']:
            h=hashlib.sha256()
            with open(t,'rb') as f:
                while b:=f.read(1<<22): h.update(b)
            if o['sha'] is None or h.hexdigest()==o['sha']: os.replace(t,p); return 'ok'
            os.remove(t)
        elif os.path.exists(t) and os.path.getsize(t)>o['size']: os.remove(t)
        time.sleep(20*(go+1))
    return 'BAD'
for d in {os.path.dirname(path(o)) for o in L}: os.makedirs(d,exist_ok=True)
def lines(f): return [l.split('\t')[0] for l in open(f).read().split('\n')] if os.path.exists(f) else []
stop=False
FAR='/mnt/bay6/cs2-data/'      # read demos rest on the other disk, with a link here: this one is busy with what the reader writes
def put(o):
    f=FAR+path(o); os.makedirs(os.path.dirname(f),exist_ok=True); os.makedirs(os.path.dirname(path(o)),exist_ok=True); shutil.copyfile(fast(o),f+'.move'); os.replace(f+'.move',f); os.symlink(f,path(o)); os.remove(fast(o))
def mover():
    by={o['path']:o for o in L}; seen=set()
    while True:
        last=stop
        for p in set(lines('trim_done.txt')+lines('trim_bad.txt'))-seen:
            if p in by and os.path.exists(fast(by[p])): put(by[p])
            if p in by: seen.add(p)
        if last and not glob.glob('fast/*.dem'): return
        time.sleep(2)
mv=threading.Thread(target=mover); mv.start()
n=0; gb=0; t0=time.time()
with ThreadPoolExecutor(6) as ex:
    for o,r in zip(L,ex.map(one,L)):
        n+=1; gb+=o['size']/1e9 if r=='ok' else 0
        if r in('BAD','FULL') or n%10==0: print(time.strftime('%H:%M'),n,'of',len(L),round(gb),'GB this run',round(gb*1000/(time.time()-t0)),'MB/s',r,o['path'] if r in('BAD','FULL') else '',flush=True)
stop=True; print('finished',flush=True); mv.join()
