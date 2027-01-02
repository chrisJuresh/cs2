#!/bin/bash
# Nuke's look-down pictures again (the game restarted under them), and a Dust 2 viewpoint that isn't behind a gate, after first13.sh. log: check/first14.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST13 DONE" check/first13.log; do sleep 2; done
i=nuke-ct-m343,nuke-t-s257,nuke-t-s260,nuke-t-s336,nuke-t-s337; t=ground_nuke_fromspawn1
run $t GROUND=1 IDS=$i TAG=$t python code/stands.py nuke; [ -f $C/$t.done ] && GROUND=1 IDS=$i TAG=$t python code/stands.py nuke cut site
for v in 1 2; do t=stand_dust2_gate$v; run $t CAM=$v IDS=dust2-ct-s124 TAG=$t python code/stands.py dust2; mkdir -p check/gate$v; [ -f $C/$t.done ] && IDS=dust2-ct-s124 TAG=$t python code/stands.py dust2 cut check/gate$v; done
echo FIRST14 DONE
