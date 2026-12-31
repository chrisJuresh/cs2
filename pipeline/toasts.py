"""Find Steam's friend pop-ups in a recording, so nobody's name ends up on the site. Usage: python code/toasts.py <tag>  ->  data/capture/<tag>_toasts.json (seconds into the video)"""
import subprocess, numpy as np, json, sys
def scan(tag):
    W,H=322,68; raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-skip_frame','nokey','-i',f'data/capture/{tag}.mkv','-vf',f'crop={W}:{H}:0:1012,format=rgb24','-fps_mode','passthrough','-copyts','-f','rawvideo','-'],capture_output=True).stdout
    F=np.frombuffer(raw,np.uint8).reshape(-1,H,W,3).astype(np.int16)                       # one frame a second: the pop-up stays about five
    r=F[:,8:64,258:280]; l=F[:,8:64,1:7]; up=F[:,2:7,20:240]
    flat=lambda a:(a.reshape(len(a),-1,3).max(2).mean(1)<48)&((a[...,2]-a[...,0]).mean((1,2))>8)&((a[...,2]-a[...,0]).mean((1,2))<20)&(a.std((1,2)).max(1)<9)
    edge=np.abs(F[:,8:64,284:300].mean((2))-F[:,8:64,262:278].mean((2))).mean((1,2))             # something else must start right of it
    hit=flat(r)&flat(l)&flat(up)&(edge>5); t=np.nonzero(hit)[0]; json.dump([int(x) for x in t],open(f'data/capture/{tag}_toasts.json','w')); return len(F),t
if __name__=='__main__':
    sys.path.insert(0,'code'); import sync, os
    for tag in sys.argv[1:]:
        sync.cached(tag)
        if not os.path.exists(f'data/capture/{tag}_toasts.json'): n,t=scan(tag); print(tag,n,'seconds checked, pop-up at',t.tolist(),flush=True)
