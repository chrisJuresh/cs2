"""How smooth a position clip plays: view shift per frame. Frames that repeat, or jump twice their neighbours, while the view is moving are what the eye sees as lag.
Usage (from F:/cs2-data): python code/lag.py <file.mp4>...   -> name, frames, moving frames, repeats, uneven steps, longest freeze"""
import subprocess,sys,os,numpy as np
from concurrent.futures import ThreadPoolExecutor
W,H=427,240; w=(np.hanning(H)[:,None]*np.hanning(W)[None]).astype(np.float32)
def sub(c,k,n,ax):
    a=c[(k[0]-1)%H,k[1]] if ax==0 else c[k[0],(k[1]-1)%W]; b=c[(k[0]+1)%H,k[1]] if ax==0 else c[k[0],(k[1]+1)%W]; m=c[k]; d=a-2*m+b; return .5*(a-b)/d if abs(d)>1e-9 else 0
def sh(A,B):
    X=A*np.conj(B); c=np.fft.irfft2(X/(abs(X)+1e-3),s=(H,W)); k=np.unravel_index(c.argmax(),c.shape); return ((k[1]+W//2)%W-W//2+sub(c,k,W,1),(k[0]+H//2)%H-H//2+sub(c,k,H,0))
def one(f):
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-i',f,'-vf',f'scale={W}:{H},format=gray','-f','rawvideo','-'],capture_output=True).stdout; F=np.frombuffer(r,np.uint8).reshape(-1,H,W).astype(np.float32)
    Q=[np.fft.rfft2((a-a.mean())*w) for a in F]; v=np.array([sh(a,b) for a,b in zip(Q,Q[1:])]); s=np.hypot(*v.T); d=np.array([abs(a-b).mean() for a,b in zip(F,F[1:])]); rep=uneven=mov=0; run=best=0
    for i in range(2,len(d)-2):
        n=np.median([d[j] for j in(i-2,i-1,i+1,i+2)])
        if n>1.2: mov+=1; rep+=d[i]<.25*n; uneven+=d[i]>1.9*n and d[i]>3 or d[i]<.5*n
        run=run+1 if d[i]<.15 else 0; best=max(best,run)
    return os.path.basename(f),len(F),mov,rep,int(uneven),best,s,d
if __name__=='__main__':
    with ThreadPoolExecutor(3) as ex:
        for q in ex.map(one,sys.argv[1:]): print(q[0][:-9],*q[1:6],flush=True)
