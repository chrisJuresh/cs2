#!/bin/bash
# Cache spawn 1, skipped by spawnfilm.py before it measured the run along the view, after first10.sh. log: check/first11.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST10 DONE" check/first10.log; do sleep 2; done
run cache_retry_fromspawn1 PROPS=1 TAG=cache_retry_fromspawn1 python -u code/spawnfilm.py cache cache-t-s258; grep "alt" $C/cache_retry_fromspawn1.out
echo FIRST11 DONE
