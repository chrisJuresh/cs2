# cameras for lineups that have none yet, leaving every other camera as it is. Usage (from F:/cs2-data): bash code/camsnew.sh <maps>
for m in "$@"; do ( cp data/capture/${m}_cams.json data/capture/${m}_cams_before.json; (cd render; SITE=site3 nice node landcams.mjs $m | tail -1 | cut -c1-200); python - $m <<'P'
import json,sys,os
m=sys.argv[1]; f=f'data/capture/{m}_cams.json'; old=json.load(open(f'data/capture/{m}_cams_before.json')); new=json.load(open(f)); add={i:v for i,v in new.items() if i not in old}; json.dump({**old,**add},open(f+'.new','w')); os.replace(f+'.new',f); print(m,'cameras added',sorted(add))
P
) & done; wait
