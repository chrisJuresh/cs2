"""How evenly a finished clip moves: the share of frames, while the picture is moving, whose step is under 65% of the frames beside it. Usage: python code/even.py <site folder> [idfile] [workers]"""
import sys; sys.path.insert(0,'code')
import subprocess, numpy as np, glob, os
from concurrent.futures import ThreadPoolExecutor
def look(f):
    raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-i',f,'-fps_mode','passthrough','-vf','scale=320:180:flags=area,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    F=np.frombuffer(raw,np.uint8).reshape(-1,180,320).astype(np.int16); d=np.abs(np.diff(F,axis=0)).mean((1,2)); mov=bad=rep=0
    for i in range(1,len(d)-1):
        a=min(d[i-1],d[i+1])
        if a<1.5 or max(d[i-1],d[i+1])>3*a: continue
        mov+=1; bad+=d[i]<.75*a; rep+=d[i]<.2*a
    return os.path.basename(f)[:-4],mov,bad,rep
if __name__=='__main__':
    ids=set(open(sys.argv[2]).read().split()) if len(sys.argv)>2 and sys.argv[2]!='-' else None
    F=[f for f in sorted(glob.glob(sys.argv[1]+'/clips/*/*.mp4')) if ids is None or os.path.basename(f)[:-4] in ids]
    with ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv)>3 else 3) as ex: R=list(ex.map(look,F))
    for r in R if ids else []: print(*r)
    M=sum(r[1] for r in R); print(sys.argv[1],'clips',len(R),'moving frames',M,'uneven %.1f%%'%(100*sum(r[2] for r in R)/max(1,M)),'repeated %.1f%%'%(100*sum(r[3] for r in R)/max(1,M)),'clips with 2 or more uneven',sum(r[2]>1 for r in R))
