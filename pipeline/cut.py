"""Cut one recording into an aim picture and a short clip per lineup.
Usage (from F:/cs2-data): python code/cut.py <tag> <map> <site folder> [workers]
Clip: the aim, the throw, then the landing camera from just before it lands. Run results.py first: it says which take is best, and only throws that landed on the pros' spot get a clip."""
import sys; sys.path.insert(0,'code')
import json, os, subprocess, sync, io, smooth, keep
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
GOOD={}
RATE={}
def pace(src,p,t0):
    """30 even frames a second. Recordings repeat a frame about every tenth (Windows hands over 54 to 56 evenly spaced pictures a second, not 60): leave those out, space the rest evenly and take every other one"""
    k=smooth.kept(src,p[0]-t0,p[1]-p[0])
    if not k: return 'fps=30,'
    drop,n=k; r=60*(n-len(drop))/n
    return "select='not("+'+'.join(f'eq(n,{i})' for i in drop)+f")',select='not(mod(n,2))',setpts=N/{r/2:.3f}/TB,"
INSMOKE=set(json.load(open('data/capture/insmoke.json'))) if os.path.exists('data/capture/insmoke.json') else set()
def cut(a):
    e,t0,src,out,m=a; i=e['id']; still=f'{out}/img/{m}/{i}.webp'; clip=f'{out}/clips/{m}/{i}.mp4'
    raw=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-ss',f"{e['aim']+.3-t0:.3f}",'-i',src,'-frames:v','1','-vf','scale=1280:720:flags=lanczos','-f','image2pipe','-c:v','png','-'],capture_output=True).stdout
    keep.picture(Image.open(io.BytesIO(raw)).convert('RGB'),still,66)
    if not GOOD.get(i): return i,os.path.getsize(still),0,''
    s=(e['run']-.7) if e.get('start') else e['rel']-.95; s=max([s]+[c+.06 for c in e['cuts'] if s<c<e['rel']]); first=(s,min(e['rel']+.85,e['cam']-.03) if e.get('cam') else e.get('off',e['end'])-.02)
    parts=[first]+([(max(e['cam']+.06,e['land']-.55),e['end']-.05+(.45 if e['id'] in INSMOKE else 0))] if e.get('cam') else [])          # thrown from inside a smoke: the picture takes half a second to clear
    a0=min(p[0] for p in parts); f=''.join(f"[0:v]trim={p[0]-a0:.3f}:{p[1]-a0:.3f},setpts=PTS-STARTPTS,{pace(src,p,t0)}scale=854:480:flags=lanczos,setsar=1"+(",drawbox=x=426:y=232:w=2:h=6:color=0x33ff66:t=fill,drawbox=x=426:y=242:w=2:h=6:color=0x33ff66:t=fill,drawbox=x=419:y=239:w=6:h=2:color=0x33ff66:t=fill,drawbox=x=429:y=239:w=6:h=2:color=0x33ff66:t=fill" if k==0 else '')+f"[p{k}];" for k,p in enumerate(parts))
    f+=''.join(f'[p{k}]' for k in range(len(parts)))+f'concat=n={len(parts)}:v=1,format=yuv420p[v]'
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',f'{a0-t0:.3f}','-t',f'{parts[-1][1]-a0+.2:.3f}','-i',src,'-filter_complex',f,'-map','[v]','-an','-fps_mode','vfr',*keep.raw(clip)],capture_output=True,text=True)
    if r.returncode and not r.stderr.strip(): r.stderr=f'ffmpeg ended early, code {r.returncode}'          # stopped from outside: it says nothing itself
    elif not r.returncode: r.stderr=keep.clip(clip,ENC)
    return i,os.path.getsize(still),os.path.getsize(clip) if os.path.exists(clip) else 0,r.stderr[:200]
ENC=['-c:v','libx264','-preset','slow','-crf','30','-profile:v','high','-threads','2']
if os.environ.get('AV1'): ENC=['-c:v','libsvtav1','-preset','6','-crf',os.environ['AV1'],'-svtav1-params','tune=0']
if __name__=='__main__':
    tag,m,out=sys.argv[1:4]; w=int(sys.argv[4]) if len(sys.argv)>4 else 5
    log=json.load(open(f'data/capture/{tag}_log.json')); src=f'data/capture/{tag}.mkv'; t0=sync.cached(tag)
    for d in(f'{out}/img/{m}',f'{out}/clips/{m}'): os.makedirs(d,exist_ok=True)
    best=json.load(open('data/capture/results.json')); good=[e for e in log if best.get(e['id'],{}).get('tag')==tag and best[e['id']]['miss']!=9998 and (e.get('alt')==best[e['id']].get('alt'))]; good=list({e['id']:e for e in good if e.get('miss',9999)==best[e['id']]['miss']}.values()); good=[e for e in good if not os.environ.get('IDS') or e['id'] in os.environ['IDS'].split(',')]; GOOD.update({e['id']:best[e['id']]['ok'] for e in good})
    with ThreadPoolExecutor(w) as ex: R=list(ex.map(cut,[(e,t0,src,out,m) for e in good]))
    print(len(good),'of',len(log),'cut; picture KB avg %.0f'%(sum(r[1] for r in R)/len(R)/1024),'clip KB avg %.0f'%(sum(r[2] for r in R)/max(1,sum(r[2]>0 for r in R))/1024),'clips',sum(r[2]>0 for r in R)); [print(r[0],r[3]) for r in R if r[3] or (GOOD[r[0]] and not r[2])]
