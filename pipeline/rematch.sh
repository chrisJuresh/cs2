#!/bin/bash
# The few half-hour films that could not be tied to their logs: shoot them again, now that every film opens with a clapperboard. Runs after newspots.sh. log: check/rematch.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
until grep -q "DOTS DONE" check/newspots.log; do sleep 20; done; sleep 30
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
ids() { python -c "import json; print(','.join(dict.fromkeys(e['id'] for e in json.load(open('$C/$1_log.json')))))" | tr -d '\r'; }
for m in vertigo cache overpass train; do run ${m}_retry_again PROPS=1 RESHOOT=half IDS=$(ids ${m}_retry_half) TAG=${m}_retry_again python code/capture.py $m; done
run mirage_retry_exactagain PROPS=1 TAG=mirage_retry_exactagain python code/exactfilm.py mirage $(ids mirage_retry_exactsmooth)          # filmed just before the clapperboard came in
for m in ancient cache; do i=$(ids stand_${m}_half_props); run stand_${m}_again PROPS=1 IDS=$i TAG=stand_${m}_again python code/stands.py $m && IDS=$i TAG=stand_${m}_again python code/stands.py $m cut site; done
echo REMATCH DONE
