#!/bin/bash
# Train's two sideways spawn throws, after first11.sh. log: check/first12.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST11 DONE" check/first11.log; do sleep 2; done
run train_retry_fromspawn1 PROPS=1 TAG=train_retry_fromspawn1 python -u code/spawnfilm.py train; grep "alt" $C/train_retry_fromspawn1.out
echo FIRST12 DONE
