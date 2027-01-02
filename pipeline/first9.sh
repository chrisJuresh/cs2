#!/bin/bash
# Which doors and glass these need (doorcheck.py), after first8.sh. log: check/first9.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST8 DONE" check/first8.log; do sleep 2; done
run nuke_retry_doorcheck PROPS=1 python -u code/doorcheck.py nuke nuke-ct-s034,nuke-ct-s086,nuke-ct-h096,nuke-ct-m049,nuke-ct-m059,nuke-ct-m078,nuke-ct-m099,nuke-ct-s028,nuke-ct-s047,nuke-ct-s079,nuke-ct-s094,nuke-ct-s097,nuke-t-f181,nuke-t-f202,nuke-t-f221,nuke-t-m186; grep "{" $C/nuke_retry_doorcheck.out | tail -16
run overpass_retry_doorcheck PROPS=1 python -u code/doorcheck.py overpass overpass-ct-h012,overpass-t-s066,overpass-t-s087,overpass-t-s088; grep "{" $C/overpass_retry_doorcheck.out | tail -4
run inferno_retry_doorcheck PROPS=1 python -u code/doorcheck.py inferno inferno-t-h382; grep "{" $C/inferno_retry_doorcheck.out | tail -1
run train_retry_doorcheck PROPS=1 python -u code/doorcheck.py train train-ct-f004; grep "{" $C/train_retry_doorcheck.out | tail -1
echo FIRST9 DONE
