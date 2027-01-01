"""Find films that lost time while recording: shorter than the time between the file's creation and its last write. Usage (from F:/cs2-data): python code/lost.py [hours back]"""
import glob,os,sys,time
from concurrent.futures import ThreadPoolExecutor
from short import dur
H=float(sys.argv[1]) if len(sys.argv)>1 else 1e6
def one(f): s=os.stat(f); b=getattr(s,'st_birthtime',s.st_ctime); return os.path.basename(f)[:-4],b,s.st_mtime-b,dur(f),os.path.exists(f[:-4]+'_t0.json')
F=[f for f in glob.glob('data/capture/*.mkv') if time.time()-os.path.getmtime(f)<H*3600 and os.path.exists(f[:-4]+'.out') and time.time()-os.path.getmtime(f)>30]
with ThreadPoolExecutor(4) as ex: R=sorted(ex.map(one,F),key=lambda r:r[1])
for t,b,w,d,ok in R:
    if w-d>1.5 or not ok: print(time.strftime('%X',time.localtime(b)),t,f'written over {w:.1f} s, film {d:.1f} s, short by {w-d:.1f} s','' if ok else 'NOT MATCHED')
print(len(R),'films looked at')
