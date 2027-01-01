#!/bin/bash
# After smokes3.sh: three position pictures with a fault of their own. Usage (from F:/cs2-data): bash code/smokes4.sh     log: data/capture/smokes4.log, ends with LAST DONE
export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
until grep -q "ALL DONE" $C/smokes3.log; do sleep 5; done
{ echo "$(date +%X) starts"
run pos_overpass_open_retake_door OPEN=pos-t-200 SUFFIX=_door python code/capture_pos.py overpass
run pos_nuke_takes_retake TAKES=pos-ct-201@2,pos-ct-201@4,pos-ct-201@5 python code/capture_pos.py nuke
run pos_inferno_takes_retake TAKES=pos-t-8@2,pos-t-8@3,pos-t-8@4 python code/capture_pos.py inferno
echo "LAST DONE $(date +%X)"; } 2>&1 | tee -a $C/smokes4.log
