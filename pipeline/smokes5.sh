#!/bin/bash
# After smokes4.sh: lineups that miss with their usual smoke up, once more with the glass broken and the doors open. Usage (from F:/cs2-data): bash code/smokes5.sh     log: data/capture/smokes5.log, ends with GLASS DONE
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
until grep -q "LAST DONE" $C/smokes4.log; do sleep 5; done
{ echo "$(date +%X) starts"
for m in ancient cache dust2 mirage overpass train; do run ${m}_retry_popen RETRY=1 PROPS=1 DOORS=open BAD=openprops_$m TRIES=1 TAG=${m}_retry_popen python code/capture.py $m 0 999; done
echo "GLASS DONE $(date +%X)"; } 2>&1 | tee -a $C/smokes5.log
