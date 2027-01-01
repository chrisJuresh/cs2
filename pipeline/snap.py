"""Does the crosshair sit on the mark while the throw winds up? Compares a clip's opening frames with its aim picture, and looks for a sudden turn before the grenade leaves.
Usage: python code/snap.py <site> <file with ids, - for stdin> [workers]   -> id, widest offset from the picture in pixels of 854, biggest single-frame turn"""
import sys,subprocess,numpy as np
from concurrent.futures import ThreadPoolExecutor
W,H=854,480; Y,X=slice(40,220),slice(200,656); w=np.outer(np.hanning(180),np.hanning(456))
def frames(a,t=None):
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','1',*(['-t',str(t)] if t else []),*a,'-vf',f'scale={W}:{H},format=gray','-f','rawvideo','-'],capture_output=True).stdout
    return np.frombuffer(r,np.uint8).reshape(-1,H,W).astype(float)
def spec(a): a=a[Y,X]; return np.fft.fft2((a-a.mean())*w)
def shift(A,B):
    F=A*np.conj(B); c=np.fft.ifft2(F/(abs(F)+1e-6)).real; y,x=np.unravel_index(c.argmax(),c.shape); return (int(x)-456 if x>228 else int(x)),(int(y)-180 if y>90 else int(y)),float(c.max())
def scan(site,i):
    m=i.split('-')[0]; V=[spec(f) for f in frames(['-i',f'{site}/clips/{m}/{i}.mp4'],1.15)]; S=spec(frames(['-i',f'{site}/img/{m}/{i}.webp'])[0])
    first=shift(S,V[0]); T=[shift(a,b) for a,b in zip(V,V[1:])]; t=max((x for x in T if x[2]>.04),key=lambda x:abs(x[0]),default=(0,0,0)); return i,first,t
if __name__=='__main__':
    ids=(sys.stdin if sys.argv[2]=='-' else open(sys.argv[2])).read().replace(',',' ').split()
    with ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv)>3 else 3) as ex:
        for i,f,t in ex.map(lambda i:scan(sys.argv[1],i),ids): print(i,'opening offset',f[:2],round(f[2],2),'| biggest turn',t[:2],round(t[2],2),flush=True)
