"""Use one take of a position as it is, with no ring round the enemy: the angle is right but the enemy is still just out of sight. Usage (from F:/cs2-data): python code/plainpos.py <site> <tag> <pos-id@take>"""
import sys,json,subprocess,io; sys.path.insert(0,'code')
import keep
from PIL import Image
out,tag,key=sys.argv[1:4]; m=tag.split('_')[1]; base,_,n=key.partition('@'); f=f'data/capture/{tag}.mkv'; t0=json.load(open(f'data/capture/{tag}_t0.json')); e=next(e for e in json.load(open(f'data/capture/{tag}_log.json')) if e['id']==key)
ff=['ffmpeg','-hide_banner','-loglevel','error','-y','-ss']
for w,k in(('view','still'),('stand','stand')): keep.picture(Image.open(io.BytesIO(subprocess.run(ff+[f'{e[k]-t0:.3f}','-i',f,'-frames:v','1','-vf','scale=1280:720:flags=lanczos','-f','image2pipe','-c:v','png','-'],check=True,capture_output=True).stdout)).convert('RGB'),f'{out}/img/{m}/{base}-{w}.webp',68)
o=f'{out}/clips/{m}/{base}-view.mp4'
if 'pose' in e:
    import poses; print(poses.clip(f,t0,e,o))
else: a=max(e['start'],e['contact']-3.2)
if 'pose' not in e: subprocess.run(ff+[f'{a-t0:.3f}','-t',f"{e['end']-a:.3f}",'-i',f,'-vf','fps=30,scale=854:480:flags=lanczos,format=yuv420p','-an',*keep.raw(o)],check=True); x=keep.clip(o,['-c:v','libx264','-preset','slow','-crf','30','-threads','2']); assert not x,x
if '_smoke_' in tag:          # with the usual smoke: where the player and the enemy are in that round, for the site's map, as in cut_pos.py
    g='data/capture/pos_smoke.json'; P=json.load(open(g)); v=json.load(open('data/capture/paths_smoke.json'))[f'{m}|{key}']; c=v['contact']; x,b=v['me'][c],v['foe'][min(c,len(v['foe'])-1)]; P[f'{m}|{base}']=dict(x=x[0],y=x[1],z=x[2],pitch=x[3],yaw=x[4],enemy=[b[0],b[1],b[2],b[4]],up=[u['kind'] for u in v['props']])
else: g='data/capture/pos_pick.json'; P=json.load(open(g)); P[f'{m}|{base}']=int(n)
json.dump(P,open(g,'w')); print('written',base)
