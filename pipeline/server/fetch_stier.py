"""Downloads every archive of the match dataset that is not here yet, newest seasons first, and checks each against its published checksum.
Usage (from F:/cs2-data): python3 fetch_stier.py (on the server, in /mnt/bay5/cs2-data)  ->  stier/*.tar, with a .tar.done beside each one that passed. Six connections per archive: GitHub gives one connection 4 MB/s here and six over 100.
Lands on the SSD and stier_loop.sh deletes each archive once it is read (the PC keeps the set in F:/cs2-data/data/raw), so at most four wait here."""
import json,re,glob,os,hashlib,subprocess,shutil,sys,time,urllib.request
API='https://api.github.com/repos/weyoung-open-lab/cs2-s-tier-demos/releases?per_page=100&page=%d'; RAW='stier/'
want={l.split()[1].lstrip('*'):l.split()[0] for f in glob.glob('sums/sums_*.txt') for l in open(f) if l.strip()}
A={}
for pg in(1,2,3):
    for r in json.load(urllib.request.urlopen(API%pg,timeout=60)):
        for a in r['assets']: A[a['name']]=(a['browser_download_url'],a['size'],r['tag_name'])
def last(n): q=re.findall(r'E(\d+)',n); return int(q[-1]) if q else 999
todo=sorted((n for n in A if n.endswith('.tar') and '_meta' not in n and not os.path.exists(RAW+n+'.done')),key=lambda n:-last(n)); os.makedirs(RAW,exist_ok=True)
print(len(A),'files listed,',len(todo),'archives to get,',round(sum(A[n][1] for n in todo)/1e9,1),'GB; no checksum for',[n for n in todo if n not in want],flush=True)
if '--list' in sys.argv:
    for n,a in sorted(A.items()): print(a[2],n,a[1])
    sys.exit()
bad=[]
for n in todo:
    while len(glob.glob(RAW+'*.tar'))>=4 or os.statvfs(RAW).f_bavail*os.statvfs(RAW).f_frsize<60e9: time.sleep(5)
    url,size,_=A[n]; t=time.time(); ok=False
    for go in range(4):
        k=6; c=size//k+1; P=[subprocess.Popen(['curl','-sSL','--fail','--retry','5','--retry-delay','5','-r',f'{i*c}-{min(size,(i+1)*c)-1}','-o',f'{RAW}{n}.{i}',url]) for i in range(k)]; [p.wait() for p in P]
        with open(RAW+n+'.part','wb') as o:
            for i in range(k):
                if os.path.exists(f'{RAW}{n}.{i}'):
                    with open(f'{RAW}{n}.{i}','rb') as f: shutil.copyfileobj(f,o,1<<22)
                    os.remove(f'{RAW}{n}.{i}')
        if os.path.exists(RAW+n+'.part') and os.path.getsize(RAW+n+'.part')==size:
            h=hashlib.sha256()
            with open(RAW+n+'.part','rb') as f:
                while b:=f.read(1<<22): h.update(b)
            ok=n not in want or h.hexdigest()==want[n]
            if ok: break
            os.remove(RAW+n+'.part')
        time.sleep(10)
    if ok:
        os.replace(RAW+n+'.part',RAW+n)
        if n in want: open(RAW+n+'.done','w').close()
    else: bad.append(n)
    print('ok ' if ok else 'BAD',n,round(size/1e9,2),'GB',round(time.time()-t),'s','' if n in want else '(no checksum)',flush=True)
print('finished, failed:',bad)
