"""Second opinion on how a recording ties to its throw log: look at several separate stretches, and ask each on its own which offset fits best
and how far ahead of the next best it is. Usage (from F:/cs2-data): python code/syncproof.py <tag> [save]
Saves data/capture/<tag>_t0.json only when every stretch agrees to within two frames, and the typical one wins clearly."""
import sys,json,numpy as np; from sync import frames
def proof(tag,fps=60,n=120):
    p=f'data/capture/{tag}.mkv'; log=json.load(open(f'data/capture/{tag}_log.json')); A=np.array(sorted(t for e in log for t in e.get('cuts',[]))); out=[]
    span=A[-1]-A[0]; t00=None
    for k,ss in enumerate((0,span*.25,span*.5,span*.75,span-n)):
        ss=float(int(ss)); d=np.r_[0,np.abs(np.diff(frames(p,fps=fps,ss=ss,n=n).astype(np.int16),axis=0)).mean((1,2))]
        # a cut is a one-frame spike against its own surroundings, however small, so grey walls count too
        m=np.array([np.median(d[max(0,i-6):i+7]) for i in range(len(d))]); c=np.clip(d/(m+.6),0,12); c=np.where(c>2.5,c,0); c=np.maximum(c,np.maximum(np.r_[0,c[:-1]],np.r_[c[1:],0])*.5)
        R=[]
        for o in np.arange(-5,45,1/fps):                 # video second = clock - A[0] + o
            i=np.round((A-A[0]+o-ss)*fps).astype(int); i=i[(i>=0)&(i<len(c))]
            R.append(c[i].mean() if len(i)>8 else 0)
        R=np.array(R); b=int(R.argmax()); far=np.r_[R[:max(0,b-6)],R[b+7:]]; i=np.round((A-A[0]+b/fps-5-ss)*fps).astype(int); i=i[(i>=0)&(i<len(c))]
        out.append((b/fps-5,R[b]/max(far.max(),.01),float((c[i]>0).mean()),len(i))); print(tag,'from %4ds: offset %.3f s, %.2f times the next best, %.0f%% of %d cuts seen'%(ss,*out[-1][:2],100*out[-1][2],out[-1][3]),flush=True)
    o=np.array([x[0] for x in out]); ok=np.ptp(o)<=2.5/fps and np.median([x[1] for x in out])>1.3          # five stretches landing on the same frame by chance, out of 3,000 places, doesn't happen
    return float(A[0]-np.median(o)),ok
if __name__=='__main__':
    t0,ok=proof(sys.argv[1]); print('t0',t0,'agrees' if ok else 'DOES NOT AGREE')
    if ok and 'save' in sys.argv: json.dump(t0,open(f'data/capture/{sys.argv[1]}_t0.json','w')); print('saved')
