#!/bin/bash
# After smokes2.sh: the Nuke lineups that stop at a door with their usual smoke up, in every state of the doors, then clips that play unevenly once more. Usage (from F:/cs2-data): bash code/smokes3.sh     log: data/capture/smokes3.log, ends with ALL DONE
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
until grep -q "^FOLLOWED" check/follow5.log 2>/dev/null; do sleep 5; done
{ echo "$(date +%X) starts"
for d in shut open away toward; do F=; [ $d = toward ] && F=FAR=590,-1433,-400; run nuke_retry_p$d RETRY=1 PROPS=1 DOORS=$d $F BAD=nukeprops TRIES=1 TAG=nuke_retry_p$d python code/capture.py nuke 0 999; done
python code/results.py > check/results.out 2>&1; python code/retake_lists.py
for m in mirage dust2 inferno nuke ancient anubis cache overpass train vertigo; do python -c "
import json,sys; A=json.load(open('data/always/$m.json')); L=[i for v in json.load(open('$C/heldrough.json')).values() for i in v if i in A]; json.dump(dict(all=L),open('$C/uneven_$m.json','w')); sys.exit(not L)" && run ${m}_retry_smooth RESHOOT=uneven_$m PROPS=1 TAG=${m}_retry_smooth python code/capture.py $m; done
echo "ALL DONE $(date +%X)"; } 2>&1 | tee -a $C/smokes3.log
