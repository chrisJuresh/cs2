"""Cut a blockfilm take into the lineup's clip: the throw, the enemy smoke going off in the fire, then the spot it was meant for, still clear.
Usage (from F:/cs2-data): python code/blockcut.py <tag> <view> <map> <out.mp4>"""
import sys; sys.path.insert(0,'code')
import json,subprocess,sync,cut,keep
tag,view,m,out=sys.argv[1:5]; e=next(e for e in json.load(open(f'data/capture/{tag}_log.json')) if e['view']==view); src=f'data/capture/{tag}.mkv'; t0=sync.cached(tag)
CROP='crop=iw*.56:ih*.56:iw*.27:ih*.06,'          # the corner of the roof
# (from, to, crop, caption)
P=[(e['rel']-.95,min(e['rel']+.85,e['cuts'][1]-.05),'',None),(e['pop']-2.3,e['pop']-.02,CROP,'Your fire on the roof, their smoke flying in'),(e['pop'],e['pop']+2.1,CROP,'It goes off up here'),(e.get('main',0)+.1,e.get('main',0)+1.75,'','B main stays clear')]
if 'main' not in e: P=[(e['run']-.7,min(e['rel']+.85,e['cam']-.05),'',None),(e['cam']+.06,e['pop']-.02,'','Your fire, with their smoke flying in'),(e['pop'],min(e['pop']+2.3,e['end']-.05),'','It goes off here, short of where they wanted it')]          # Nuke: one camera sees all of it
a0=min(p[0] for p in P); G=cut.__dict__; X='drawbox=x=426:y=232:w=2:h=6:color=0x33ff66:t=fill,drawbox=x=426:y=242:w=2:h=6:color=0x33ff66:t=fill,drawbox=x=419:y=239:w=6:h=2:color=0x33ff66:t=fill,drawbox=x=429:y=239:w=6:h=2:color=0x33ff66:t=fill'
say=lambda t:f",drawtext=fontfile='C\\:/Windows/Fonts/seguisb.ttf':text='{t}':x=24:y=h-52:fontsize=24:fontcolor=white:box=1:boxcolor=0x14110f@0.72:boxborderw=10"
f=''.join(f"[0:v]trim={a-a0:.3f}:{b-a0:.3f},setpts=PTS-STARTPTS,{cut.pace(src,(a,b),t0)}{c}scale=854:480:flags=lanczos,setsar=1"+(','+X if k==0 else '')+(say(t) if t else '')+f"[p{k}];" for k,(a,b,c,t) in enumerate(P))+''.join(f'[p{k}]' for k in range(len(P)))+f'concat=n={len(P)}:v=1,format=yuv420p[v]'
r=subprocess.run(['ffmpeg','-hide_banner','-loglevel','error','-y','-ss',f'{a0-t0:.3f}','-t',f'{max(p[1] for p in P)-a0+.2:.3f}','-i',src,'-filter_complex',f,'-map','[v]','-an','-fps_mode','vfr',*keep.raw(out)],capture_output=True,text=True); print(r.stderr[:600] or keep.clip(out,cut.ENC) or 'cut',out)
