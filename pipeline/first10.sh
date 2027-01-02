#!/bin/bash
# A smoke that rolls into a fire where it lands (fire lit as it arrives instead), and the two lineups whose film never lined up with its log. After first9.sh. log: check/first10.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST9 DONE" check/first9.log; do sleep 2; done
for L in 7 4 2; do run dust2_retry_late${L}_fire LEAD=.$L TAG=dust2_retry_late${L}_fire python -u code/late.py dust2 late dust2-ct-s011; grep "GOOD" $C/dust2_retry_late${L}_fire.out && break; grep miss $C/dust2_retry_late${L}_fire.out | tail -1; done
run mirage_retry_exactfirst PROPS=1 TAG=mirage_retry_exactfirst python -u code/exactfilm.py mirage mirage-ct-s108; grep s108 $C/mirage_retry_exactfirst.out | tail -2
run cache_retry_first PROPS=1 RESHOOT=half IDS=cache-t-h230 TAG=cache_retry_first python -u code/capture.py cache; tail -2 $C/cache_retry_first.out
echo FIRST10 DONE
