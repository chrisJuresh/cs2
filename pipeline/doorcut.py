"""Put the door's opening shot in front of the clip, with what to do written on it, and keep a small label on the rest.
Usage (from F:/cs2-data): python code/doorcut.py <tag> <site> [ids,comma]. Keeps the plain clip in data/capture/plainclips, and starts from it every time, so it can be run again. Run it after recut.py."""
import sys; sys.path.insert(0,'code')
import json,os,shutil,subprocess,sync,cut,hashlib
TEXT=dict(open=('Open this door first','Door open'),away=('Open this door first, away from you','Door open, swung away'),toward=('Open this door first, toward you','Door open, swung toward you'),shut=('Keep this door closed','Door closed'))
GLASS=dict(open=('Break this glass first','Glass broken'),shut=('Leave this glass whole','Glass whole'))
FONT="drawtext=fontfile='C\\:/Windows/Fonts/seguisb.ttf':text='{}':x=24:y={}:fontsize={}:fontcolor=white:box=1:boxcolor=0x14110f@0.72:boxborderw={}"
def one(e,src,t0,site):
    i=e['id']; m=i.split('-')[0]; f=f'{site}/clips/{m}/{i}.mp4'; keep=f'data/capture/plainclips/{i}.mp4'; mark=keep+'.json'; os.makedirs('data/capture/plainclips',exist_ok=True); md=lambda p:hashlib.md5(open(p,'rb').read()).hexdigest()
    if not os.path.exists(f): return i,'no clip'
    if not(os.path.exists(mark) and json.load(open(mark))==md(f)): shutil.copy2(f,keep)          # a clip this script did not make is a fresh, plain one
    say,tag=(GLASS if e.get('glass') else TEXT)[e['need'] if not e.get('glass') or e['need'] in GLASS else 'open']; a,b=e['cuts'][0]+.25,e['go']+1.45
    g=f"[0:v]{cut.pace(src,(a,b),t0)}scale=854:480:flags=lanczos,setsar=1,{FONT.format(say,'h-56',28,11)}[a];[1:v]fps=30,setsar=1,{FONT.format(tag,'h-44',19,8)}[b];[a][b]concat=n=2:v=1,format=yuv420p[v]"
    r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',f'{a-t0:.3f}','-t',f'{b-a:.3f}','-i',src,'-i',keep,'-filter_complex',g,'-map','[v]','-an','-fps_mode','vfr',*cut.ENC,'-movflags','+faststart',f+'.new.mp4'],capture_output=True,text=True)
    if r.returncode: return i,r.stderr[:300]
    os.replace(f+'.new.mp4',f); json.dump(md(f),open(mark,'w')); return i,'ok'
if __name__=='__main__':
    tag,site=sys.argv[1:3]; ids=sys.argv[3].split(',') if len(sys.argv)>3 else None; t0=sync.cached(tag)
    for e in json.load(open(f'data/capture/{tag}_log.json')):
        if not ids or e['id'] in ids: print(*one(e,f'data/capture/{tag}.mkv',t0,site),flush=True)
