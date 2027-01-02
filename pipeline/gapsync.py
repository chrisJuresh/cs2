"""For a recording with seconds missing from the middle: line up each stretch with the log on its own. Usage: python code/gapsync.py <tag>  -> prints, per two minutes of film, how far the log is from the file's start"""
import sys,json,numpy as np; sys.path.insert(0,'code'); from sync import frames
tag=sys.argv[1]; fps=60; L=json.load(open(f'data/capture/{tag}_log.json')); A=np.array(sorted({c for e in L for c in e['cuts']})); K=json.load(open(f'data/capture/{tag}_clap.json')); base=K[0]; ss=int(sys.argv[2]) if len(sys.argv)>2 else 0; out=[]
while True:
    F=frames(f'data/capture/{tag}.mkv',fps=fps,ss=ss,n=60).astype(np.int16)
    if len(F)<300: break
    d=np.r_[0,np.abs(np.diff(F,axis=0)).mean((1,2))]; m=np.array([np.median(d[max(0,i-6):i+7]) for i in range(len(d))]); c=np.clip(d/(m+.6),0,12); c=np.where(c>2.5,c,0); c=np.maximum(c,np.maximum(np.r_[0,c[:-1]],np.r_[c[1:],0])*.5)
    T=np.r_[K,A]-base; best=[]
    for o in np.arange(-15,16,1/fps):          # film second = log second + o
        i=np.round((T+o-ss)*fps).astype(int); i=i[(i>=0)&(i<len(c))]; best.append((c[i].mean() if len(i)>=5 else 0,o,len(i),(c[i]>0).mean() if len(i) else 0))
    best.sort(reverse=True); b=best[0]; r=next((x for x in best if abs(x[1]-b[1])>.1),b); print(f'{ss:5d} s  offset {b[1]:+.3f}  lead {b[0]/max(r[0],.01):.2f}  seen {b[3]:.0%} of {b[2]}',flush=True); ss+=60
