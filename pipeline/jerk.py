"""Find sudden view jumps in published clips: the picture shifts far between two frames, then settles. Usage: python code/jerk.py <site> <ids file or - > [sample]"""
import subprocess,sys,json,glob,os,random,numpy as np
from concurrent.futures import ThreadPoolExecutor
def shift(a,b):
    F=np.fft.rfft2(a-a.mean())*np.conj(np.fft.rfft2(b-b.mean())); F/=np.abs(F)+1e-6; c=np.fft.irfft2(F,s=a.shape); y,x=np.unravel_index(c.argmax(),c.shape); h,w=a.shape
    return (x if x<w/2 else x-w),(y if y<h/2 else y-h),float(c.max())
def scan(f):
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-i',f,'-vf','scale=160:90,format=gray','-f','rawvideo','-'],capture_output=True).stdout
    V=np.frombuffer(r,np.uint8).reshape(-1,90,160).astype(np.float32); d=np.abs(np.diff(V,axis=0)).mean((1,2)); out=[]
    for k in range(len(d)):
        near=np.median(d[max(0,k-4):k+5]); 
        if d[k]>12 and d[k]>3.5*near: x,y,c=shift(V[k],V[k+1]); out.append((round((k+1)/30,2),round(float(d[k])),int(x),int(y),round(c,2)))
    return f,len(V)/30,out
if __name__=='__main__':
    ids=open(sys.argv[2]).read().split() if sys.argv[2]!='-' else random.Random(1).sample([f'{f.split(os.sep)[-2]}/{os.path.basename(f)[:-4]}' for f in glob.glob(sys.argv[1]+'/clips/*/*.mp4') if 'pos-' not in f],int(sys.argv[3]))
    with ThreadPoolExecutor(3) as ex:
        for f,n,o in ex.map(scan,[f'{sys.argv[1]}/clips/{i}.mp4' for i in ids]): print(f.split('clips/')[1],round(n,1),o)
