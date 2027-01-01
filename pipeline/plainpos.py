"""Use one take of a position as it is, with no ring round the enemy: the angle is right but the enemy is still just out of sight. Usage (from F:/cs2-data): python code/plainpos.py <site> <tag> <pos-id@take>"""
import sys,json,subprocess
out,tag,key=sys.argv[1:4]; m=tag.split('_')[1]; base,_,n=key.partition('@'); f=f'data/capture/{tag}.mkv'; t0=json.load(open(f'data/capture/{tag}_t0.json')); e=next(e for e in json.load(open(f'data/capture/{tag}_log.json')) if e['id']==key)
ff=['ffmpeg','-hide_banner','-loglevel','error','-y','-ss']
for w,k in(('view','still'),('stand','stand')): subprocess.run(ff+[f'{e[k]-t0:.3f}','-i',f,'-frames:v','1','-vf','scale=1280:720:flags=lanczos','-c:v','libwebp','-quality','68','-compression_level','6',f'{out}/img/{m}/{base}-{w}.webp'],check=True)
a=max(e['start'],e['contact']-3.2); subprocess.run(ff+[f'{a-t0:.3f}','-t',f"{e['end']-a:.3f}",'-i',f,'-vf','fps=30,scale=854:480:flags=lanczos,format=yuv420p','-an','-c:v','libx264','-preset','slow','-crf','30','-threads','2','-movflags','+faststart',f'{out}/clips/{m}/{base}-view.mp4'],check=True)
g='data/capture/pos_pick.json'; P=json.load(open(g)); P[f'{m}|{base}']=int(n); json.dump(P,open(g,'w')); print('written',base)
