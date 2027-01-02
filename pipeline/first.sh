#!/bin/bash
# Lineup films that go ahead of the position refilms (the queue waits on data/capture/HOLD). Same jobs and .done marks as rematch.sh, which then skips them. log: check/first.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=1; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
ids() { python -c "import json; print(','.join(dict.fromkeys(e['id'] for e in json.load(open('$C/$1_log.json')))))" | tr -d '\r'; }
while tasklist | grep -qi ffmpeg && [ -z "$NOWAIT" ] && ! [ -f check/first.go ]; do sleep 2; done; sleep 6
for m in vertigo cache overpass train; do run ${m}_retry_again PROPS=1 RESHOOT=half IDS=$(ids ${m}_retry_half) TAG=${m}_retry_again python code/capture.py $m; done
run mirage_retry_exactagain PROPS=1 TAG=mirage_retry_exactagain python code/exactfilm.py mirage $(ids mirage_retry_exactsmooth)
for m in ancient cache; do i=$(ids stand_${m}_half_props); run stand_${m}_again PROPS=1 IDS=$i TAG=stand_${m}_again python code/stands.py $m && IDS=$i TAG=stand_${m}_again python code/stands.py $m cut site; done
echo FIRST DONE
