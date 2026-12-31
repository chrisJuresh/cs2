"""Find clips that caught the death screen: the whole picture turns red. Usage: python code/redscan.py <site> <part> <parts>"""
import sys,glob,os,subprocess,numpy as np
from concurrent.futures import ThreadPoolExecutor
F=sorted(glob.glob(sys.argv[1]+'/clips/*/*.mp4'))[int(sys.argv[2])::int(sys.argv[3])]
def scan(f):
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-skip_frame','nokey','-i',f,'-vf','scale=32:18,format=rgb24','-fps_mode','passthrough','-f','rawvideo','-'],capture_output=True).stdout
    e=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-threads','1','-sseof','-0.4','-i',f,'-vf','fps=5,scale=32:18,format=rgb24','-f','rawvideo','-'],capture_output=True).stdout
    V=np.frombuffer(r+e,np.uint8).reshape(-1,18,32,3).astype(float).mean((1,2)); return f,float((V[:,0]/(V[:,1:].max(1)+1)).max())
with ThreadPoolExecutor(2) as ex:
    for f,x in ex.map(scan,F):
        if x>1.9: print(os.path.basename(f),round(x,2),flush=True)
print('checked',len(F))
