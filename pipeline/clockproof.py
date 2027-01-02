"""Tie a recording to its throw log using the file's own clock first: its last write is the end of the film, on the same clock as the log, which fixes the offset to about half a second.
Then slide the whole log inside that window only, and take the place where most cuts fall. Repeat throws from one spot have no visible cut, so a low share is normal: what counts is the lead over the rest of the window.
Usage (from F:/cs2-data): python code/clockproof.py <tag>... [save]     compares with the saved match; save replaces it when the lead is clear"""
import sys,os,json,subprocess,numpy as np; sys.path.insert(0,'code'); from sync import frames
def clock(tag):
    v=f'data/capture/{tag}.mkv'; d=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',v],capture_output=True,text=True).stdout); return os.stat(v).st_mtime-d-.08
def match(tag,fps=60,lo=-.7,hi=1.0):
    A=np.array(sorted(min(e['cuts']) for e in json.load(open(f'data/capture/{tag}_log.json')) if e.get('cuts')))          # only the jump to each throw: later ones can be doors swinging or a re-aim on the spot
    if len(A)<6: A=np.array(sorted({c for e in json.load(open(f'data/capture/{tag}_log.json')) for c in e.get('cuts',[])}))          # a few takes only: every jump counts
    c0=clock(tag); d=[0]; last=None; ss=0; K=f'data/capture/{tag}_clap.json'
    if os.path.exists(K):          # the clapperboard at the start settles it: nine hard jumps at uneven moments
        F=frames(f'data/capture/{tag}.mkv',fps=fps,ss=0,n=25).astype(np.int16); r=score([0]+list(np.abs(np.diff(F,axis=0)).mean((1,2))),np.array(json.load(open(K))),c0,fps,-5,16); print(tag,'clapperboard: %.1f times the next best, %.0f%% of %d seen'%(r[2],r[3]*100,r[4]),flush=True)
        if r[3]>=.75 and r[2]>1.6: return r[0],r[1],99.,r[3],r[4]
    while True:          # two minutes at a time, to keep memory low
        F=frames(f'data/capture/{tag}.mkv',fps=fps,ss=ss,n=120).astype(np.int16)
        if not len(F): break
        if last is not None: d.append(np.abs(F[0]-last).mean())
        d+=list(np.abs(np.diff(F,axis=0)).mean((1,2))); last=F[-1]; ss+=120
        if len(F)<120*fps-5: break
        r=score(d,A,c0,fps,lo,hi)          # the film's first minutes are usually plenty, and spare the video decoder while the game records
        if r[2]>2.5 and r[4]>=8 and r[3]>=.6: return r
    r=score(d,A,c0,fps,lo,hi)
    if r[3]<.6:          # the file's clock can be seconds out when the game or the PC stalled: look further, with every jump
        q=score(d,np.array(sorted({c for e in json.load(open(f'data/capture/{tag}_log.json')) for c in e.get('cuts',[])})),c0,fps,-5,6)
        if q[3]>=.7 and q[2]>2: return q
    return r
def score(d,A,c0,fps,lo,hi):
    d=np.array(d); m=np.array([np.median(d[max(0,i-6):i+7]) for i in range(len(d))]); c=np.clip(d/(m+.6),0,12); c=np.where(c>2.5,c,0); c=np.maximum(c,np.maximum(np.r_[0,c[:-1]],np.r_[c[1:],0])*.5)
    O=np.arange(lo,hi,1/fps); R=[]
    for o in O: i=np.round((A-c0+o)*fps).astype(int); i=i[(i>=0)&(i<len(c))]; R.append(c[i].mean())
    R=np.array(R); b=int(R.argmax()); far=np.r_[R[:max(0,b-4)],R[b+5:]]; i=np.round((A-c0+O[b])*fps).astype(int); i=i[(i>=0)&(i<len(c))]
    return c0-O[b],float(O[b]),float(R[b]/max(far.max(),.01)),float((c[i]>0).mean()),len(i)
if __name__=='__main__':
    for t in [x for x in sys.argv[1:] if x!='save']:
        f=f'data/capture/{t}_t0.json'; old=json.load(open(f)) if os.path.exists(f) else None; t0,o,lead,seen,n=match(t)
        print(t,'%+.2f s from the clock, %.2f times the next best, %.0f%% of %d cuts seen |'%(o,lead,seen*100,n),'no match saved' if old is None else 'saved match differs by %+.3f s'%(old-t0),flush=True)
        if 'save' in sys.argv and lead>1.3 and -.1<o<.4: json.dump(t0,open(f,'w')); print('  saved')
