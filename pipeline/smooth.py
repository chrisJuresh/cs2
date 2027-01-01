"""Even out recordings: asking Windows for 60 pictures a second gives 54 to 56, evenly spaced, and the recorder fills the gaps by repeating one roughly every tenth frame. (Taking every picture and picking 60 a second was tried: no repeats, but uneven steps.)
kept(src,start,length) -> the frames to leave out, or None if the recording is already even. Leaving them out and spacing the rest evenly gives back the real movement."""
import sys; sys.path.insert(0,'code')
import numpy as np, stutter
def repeats(d):
    """frames that repeat the one before them; d[i] is the change from frame i to i+1"""
    out=[]
    for i,x in enumerate(d):
        a,b=d[max(0,i-5):i],d[i+1:i+6]; m=min(np.median(a),np.median(b)) if len(a) and len(b) else 0
        if m>.12 and x<.2*m: out.append(i+1)
    return out
def kept(src,ss,n):
    d=stutter.look(src,ss,n); R=repeats(d); N=len(d)+1
    if len(R)<max(2,N/40): return None
    full=[]; last=None                                  # where nothing moves a repeat can't be seen: carry the rhythm on, it makes no difference to the picture
    for r in R+[N+5]:
        while last is not None and r-last>15: last+=10; full.append(last)
        if r<N: full.append(r); last=r
    return sorted(k for k in set(full) if k<N),N
