"""Drive a private CS2 session over its console port and record the window.
The player's own video settings are swapped for a high-quality 16:9 set while recording and put back by restore()."""
import socket, threading, time, subprocess, secrets, glob, os, shutil, re, json
STEAM='C:/Program Files (x86)/Steam/'; HOME='F:/cs2-data/data/capture/'; os.makedirs(HOME,exist_ok=True)
VIDEO=sorted(glob.glob(STEAM+'userdata/*/730/local/cfg/cs2_video.txt')); KEEP=HOME+'player_cfg/'
HQ={'defaultres':'1920','defaultresheight':'1080','fullscreen':'0','coop_fullscreen':'0','nowindowborder':'1','aspectratiomode':'1','mat_vsync':'0','shaderquality':'1','r_texturefilteringquality':'5','msaa_samples':'8','videocfg_shadow_quality':'3','videocfg_dynamic_shadows':'1','videocfg_texture_detail':'2','videocfg_particle_detail':'3','videocfg_ao_detail':'2','videocfg_hdr_detail':'3','videocfg_fsr_detail':'0','videocfg_parallax_detail':'1','r_low_latency':'0'}
def running(): return 'cs2.exe' in subprocess.run(['tasklist','/FI','IMAGENAME eq cs2.exe'],capture_output=True,text=True).stdout
def quality():
    assert not running(),'CS2 is running'; assert len(VIDEO)==1
    if not os.path.exists(KEEP): shutil.copytree(os.path.dirname(VIDEO[0]),KEEP)   # every config file: the game saves sound and other settings on exit too
    t=open(KEEP+'cs2_video.txt',encoding='utf8').read()
    for k,v in HQ.items(): t=re.sub(rf'("setting\.{k}"\s+)"[^"]*"',rf'\g<1>"{v}"',t)
    open(VIDEO[0],'w',encoding='utf8').write(t)
def restore():
    """put every config file of the player's back; the copy is kept, renamed, in case it is ever needed"""
    assert not running(),'close CS2 first, or it will write its own settings over these'
    if not os.path.exists(KEEP): return print('nothing to restore')
    for f in os.listdir(KEEP): shutil.copy2(KEEP+f,os.path.dirname(VIDEO[0]))
    os.rename(KEEP,HOME+'player_cfg_restored_%d'%time.time()); print('player settings restored')
LAST=None
class Con:
    def __init__(s,port,pw):
        global LAST; LAST=s
        s.k=socket.create_connection(('127.0.0.1',port),5); s.k.settimeout(None); s.buf=[]; s.lock=threading.Lock(); s.alive=True
        s.k.sendall(f'PASS {pw}\r\n'.encode()); threading.Thread(target=s._rd,daemon=True).start()
    def _rd(s):
        r=b''
        try:
            while True:
                d=s.k.recv(65536)
                if not d: break
                r+=d; *L,r=r.split(b'\n')
                with s.lock: s.buf+=[(time.time(),l.decode('utf8','replace').strip()) for l in L]; s.buf=s.buf[-20000:]
        except OSError: pass
        s.alive=False
    def again(s,wait=20):
        """the game sometimes drops the connection when the PC is flat out: join again on the same object"""
        try: s.k.close()
        except OSError: pass
        port,pw=json.load(open(HOME+'session.json')); end=time.time()+wait
        while True:
            try: return s.__init__(port,pw)
            except OSError:
                if time.time()>end: raise
                time.sleep(1)
    def __call__(s,*c):
        for x in c: s.k.sendall((x+'\r\n').encode())
        return time.time()
    def ack(s,c,word,limit=1.5):
        """send, and return the moment the game answers that it has run the line"""
        with s.lock: mark=time.time()
        s(c+'; echo '+word); end=mark+limit
        while time.time()<end:
            time.sleep(.003)
            with s.lock: q=next((t for t,l in reversed(s.buf) if t>=mark and word in l),None)
            if q: return q
        return time.time()
    def ask(s,c,wait=.4,pat=None,limit=3):
        with s.lock: n=len(s.buf); mark=time.time()
        s(c); end=time.time()+(limit if pat else wait)
        while time.time()<end:
            time.sleep(.02); L=[l for t,l in list(s.buf) if t>=mark]
            if pat and any(re.search(pat,l) for l in L): break
        return [l for t,l in list(s.buf) if t>=mark]
def launch():
    quality(); port=27591; pw=secrets.token_hex(12); json.dump([port,pw],open(HOME+'session.json','w'))
    subprocess.Popen([STEAM+'steam.exe','-applaunch','730','-insecure','-console','-novid','-netconport',str(port),'-netconpassword',pw])
    return attach(150)
def attach(wait=5):
    port,pw=json.load(open(HOME+'session.json')); end=time.time()+wait
    while True:
        try: return Con(port,pw)
        except OSError:
            if time.time()>end: raise
            time.sleep(1)
def record(path,fps=60,q=19):
    """high-bitrate working recording of the game window; returns the ffmpeg process"""
    for k in range(5):                                          # now and then the window capture never starts and its process hangs: go on only once film is being written
        if os.path.exists(path): os.remove(path)
        p=subprocess.Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-filter_complex',f'gfxcapture=window_exe=cs2.exe:capture_cursor=0:max_framerate={fps},hwdownload,format=bgra,fps={fps}','-c:v','h264_nvenc','-preset','p4','-cq',str(q),'-bf','0','-g',str(fps),path],stdin=subprocess.PIPE,stderr=open(HOME+'ffmpeg.log','a')); end=time.time()+12
        while time.time()<end and p.poll() is None:
            if os.path.exists(path) and os.path.getsize(path)>0: clap(path); return p
            time.sleep(.1)
        p.kill(); p.wait(10); print('recording did not start, try',k+2,flush=True); time.sleep(3)
    # a graphics driver error leaves the game running but its window gives no more pictures: close it, and the queue opens a fresh one for the next try
    try: LAST('quit')
    except Exception: pass
    for _ in range(20):
        if not running(): break
        time.sleep(1)
    else: subprocess.run(['taskkill','/IM','cs2.exe','/F'],capture_output=True); time.sleep(8)          # a frozen picture also stops it quitting
    raise SystemExit('recording would not start')
def clap(path):
    """a clapperboard: look from floor to sky and back at uneven moments, so the film can be tied to its log however few takes it holds. Written next to it as <tag>_clap.json"""
    import json as J; f=path[:-4]+'_clap.json'; T=[]
    if os.path.exists(f): os.remove(f)
    if LAST is None or not LAST.alive: return
    try:
        time.sleep(.8)
        for k,gap in enumerate([.45,.8,.35,1.0,.55,.3,.9,.65,.4]): T.append(LAST(f'setang {[75,-25][k%2]} {(k*130)%360} 0')); time.sleep(gap)
        J.dump(T,open(f,'w'))
    except OSError: pass
def stop(p):
    try: p.stdin.write(b'q'); p.stdin.flush()
    except OSError: pass          # the game closed first and took the recorder with it: the takes are still logged
    p.wait(20)
