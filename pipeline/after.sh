#!/bin/bash
# After the main retakes: the lineups whose door was opened from the wrong side, then the lineup reticle. Usage (from F:/cs2-data): bash code/after.sh
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
until grep -q "RETAKES DONE" $C/retakes.log; do sleep 3; done
RETRY=1 DOORS=toward FAR=590,-1433,-400 BAD=far_nuke TRIES=2 TAG=nuke_retry_toward1 python code/capture.py nuke 0 999 > $C/nuke_retry_toward1.out 2>&1; tail -1 $C/nuke_retry_toward1.out; grep -q " recorded " $C/nuke_retry_toward1.out && touch $C/nuke_retry_toward1.done
python code/reticle.py > check/reticle.out 2>&1; tail -2 check/reticle.out
echo "AFTER DONE $(date +%X)"
