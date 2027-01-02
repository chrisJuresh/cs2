"""Tie a recording to its throw log: every teleport is a hard cut, so slide the log along the video until the cuts line up."""
import subprocess, numpy as np, json
def frames(path,w=96,h=54,fps=60,ss=0,n=9999):
    raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-hwaccel','cuda','-hwaccel_output_format','cuda','-ss',str(ss),'-t',str(n),'-i',path,'-vf',f'scale_cuda={w}:{h},hwdownload,format=nv12,fps={fps},format=gray','-f','rawvideo','-'],capture_output=True).stdout
    return np.frombuffer(raw,np.uint8).reshape(-1,h,w)
def offset(path,log,fps=60):
    """returns t0 so that video second = clock - t0, the share of cuts found there, and how much each cut is out"""
    def cuts(ss,n):
        F=frames(path,fps=fps,ss=ss,n=n).astype(np.int16); d=np.abs(np.diff(F,axis=0)).mean((1,2)); d=np.r_[0,d]
        return np.convolve((d>np.maximum(6,3*np.r_[0,d[:-1]])).astype(float),[.5,1,.5],'same')
    dur=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',path],capture_output=True,text=True).stdout.strip())
    cut=cuts(0,200); A=np.array(sorted(t for e in log for t in e.get('cuts',[]))); T=A[A<A[0]+185]; base=T[0]; best=(-1,0)
    for o in range(0,min(len(cut),fps*40)):
        i=np.round((T-base)*fps).astype(int)+o; i=i[i<len(cut)]; s=cut[i].sum()
        if s>best[0]: best=(s,o)
    o=best[1]; err=[]
    for t in T:
        i=int(round((t-base)*fps))+o; w=cut[max(0,i-8):i+9]
        if w.size and w.max()>=1: err.append((int(np.argmax(w))-min(8,i))/fps*1000)
    if dur>300:                                      # the same offset must still hold at the end of the recording
        z=dur-60; tail=cuts(z,60); B=[t for t in A if z+1<t-base+o/fps<dur-1]; got=[]
        for t in B:
            i=int(round((t-base+o/fps-z)*fps)); w=tail[max(0,i-10):i+11]
            if w.size and w.max()>=1: got.append((int(np.argmax(w))-min(10,i))/fps*1000)
        print('at the end: %d of %d cuts found, median %.0f ms out'%(len(got),len(B),np.median(got) if got else -1)); assert B==[] or len(got)>=len(B)*.4,'recording drifts'
    return base-o/fps, len(err)/len(T), np.percentile(err,[5,50,95]) if err else None, dur
def cached(tag):
    """offset of a recording, worked out once: the file's clock narrows it to half a second, the cuts settle it. On 64 films matched by cuts alone the clock was within .2 s"""
    import os; f=f'data/capture/{tag}_t0.json'
    if not os.path.exists(f):
        from clockproof import match
        t0,o,lead,seen,n=match(tag); print(tag,'%+.2f s from the clock, %.2f times the next best, %.0f%% of %d cuts seen'%(o,lead,seen*100,n),flush=True)
        assert (lead>1.3 and -.1<o<.4) or lead>3 or (lead>2 and seen>=.7) or (-.52<o<-.42 and seen>=.5),'recording and log do not line up'
        json.dump(t0,open(f,'w'))
    return json.load(open(f))
if __name__=='__main__':
    import sys; t=sys.argv[1]; print(offset(f'data/capture/{t}.mkv',json.load(open(f'data/capture/{t}_log.json'))))
