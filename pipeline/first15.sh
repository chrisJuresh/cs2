#!/bin/bash
# The opening shots of the doors some lineups need open, after first14.sh. log: check/first15.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST14 DONE" check/first14.log; do sleep 2; done
for m in nuke overpass; do run ${m}_doorintro python -u code/doorintro.py $m; done
echo FIRST15 DONE
