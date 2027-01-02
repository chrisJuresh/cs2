#!/bin/bash
# The 12 lineups that missed with their usual smoke or fire already up (late.py), after first3.sh. log: check/first4.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST3 DONE" check/first3.log; do sleep 2; done
run nuke_retry_late_fire python -u code/late.py nuke late nuke-t-s125,nuke-t-s133,nuke-t-s135,nuke-t-s138,nuke-t-s141,nuke-t-s173,nuke-t-s215,nuke-t-s226; grep "miss" $C/nuke_retry_late_fire.out | cut -c1-170
run nuke_retry_spots_fire python -u code/late.py nuke spots nuke-ct-s034,nuke-ct-s086; grep "miss" $C/nuke_retry_spots_fire.out | cut -c1-170
run ancient_retry_spots_fire python -u code/late.py ancient spots ancient-ct-h110; grep "miss" $C/ancient_retry_spots_fire.out | cut -c1-170
run dust2_retry_spots_fire python -u code/late.py dust2 spots dust2-ct-s011; grep "miss" $C/dust2_retry_spots_fire.out | cut -c1-170
echo FIRST4 DONE
