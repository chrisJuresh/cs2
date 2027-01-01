#!/bin/bash
# After smokes.sh: film again what the dropping bug spoiled on Mirage and Dust 2 (a second smoke that never came), dots whose view changed, and anything that plays unevenly. Survives a crash. Usage (from F:/cs2-data): bash code/smokes2.sh     log: data/capture/smokes2.log, ends with FIXES DONE
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
until grep -q "SMOKES DONE" $C/smokes.log; do sleep 5; done
{ echo "$(date +%X) starts"
run stand_mirage_fix_props PROPS=1 TAG=stand_mirage_fix_props python code/stands.py mirage
for m in mirage dust2; do run pos_${m}_smoke_retake_fix PROPS=1 SUFFIX=_fix python code/capture_pos.py $m; run hold_${m}_fix TAG=hold_${m}_fix python code/holdshots.py $m; done
run mirage_retry_two RESHOOT=props PROPS=1 TAG=mirage_retry_two IDS=mirage-t-f201,mirage-t-f212,mirage-t-f246,mirage-t-f265,mirage-t-m288,mirage-t-h304,mirage-t-m305,mirage-t-f311,mirage-t-h370 python code/capture.py mirage
echo "FIXES DONE $(date +%X)"; } 2>&1 | tee -a $C/smokes2.log
