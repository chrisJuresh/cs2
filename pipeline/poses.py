"""Put a clip together from a recording made one pose at a time (capture_pos.py): one frame for every pose, so the movement is perfectly even whatever the PC was doing.
clip(recording, its start time, log entry, file to write) -> the share of poses whose own picture was found"""
import subprocess,keep,numpy as np
W,H=854,480
def clip(f,t0,e,o,fps=30):
    P=np.array(e['pose']); a=P[0]-t0-.2; b=P[-1]-t0+.45; n=W*H*3
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',f'{a:.3f}','-t',f'{b-a:.3f}','-i',f,'-vf',f'fps=60,scale={W}:{H}:flags=lanczos,format=rgb24','-f','rawvideo','-'],capture_output=True).stdout
    F=np.frombuffer(r,np.uint8).reshape(-1,H,W,3); s=F[:,::4,::4].astype(np.int16); d=np.array([0]+[np.abs(x-y).mean() for x,y in zip(s,s[1:])]); k=(P-t0-a)*60
    def at(l): return np.clip(np.round(k+l).astype(int),0,len(d)-1)
    lag=max(np.arange(3,11.5,.5),key=lambda l:sum(d[max(0,q-1):q+2].max() for q in at(l)[1:]))              # how long after the game's answer the new picture appears: about an eighth of a second
    E=np.append(at(lag),min(at(lag)[-1]+4,len(d)-1)); C=E.copy(); seen=0
    for n,q in enumerate(E[1:-1],1):                                                                     # the game moves on its own beat, a few frames either way: find the real change near the expected one
        lo=max(C[n-1]+2,q-3); w=d[lo:q+4]
        if len(w) and w.max()>1 and w.max()>2.5*np.median(w): C[n]=lo+int(w.argmax()); seen+=1
    I=np.maximum.accumulate(np.clip(np.maximum(C[:-1],C[1:]-1),0,len(F)-1)); still=seen/max(1,len(P)-1)
    p=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','-','-vf','format=yuv420p','-an',*keep.raw(o)],stdin=subprocess.PIPE)
    for i in I: p.stdin.write(F[i].tobytes())
    p.stdin.close(); x=p.wait() or keep.clip(o,['-c:v','libx264','-preset','slow','-crf','28','-threads','2']); assert not x,x; return round(still,2),float(lag),len(I)
