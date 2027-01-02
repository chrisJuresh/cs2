#!/bin/bash
# Every other throw near a door or a window: does it land with it shut or whole? After first15.sh. log: check/first16.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d' | sed 's/while \[ -d $C\/HOLD \]; do sleep 2; done; //')"
until grep -q "FIRST15 DONE" check/first15.log; do sleep 2; done
ids() { python code/doorids.py $1 $2 | tr -d '\r'; }
for m in nuke overpass cache inferno; do i=$(ids $m door); [ -n "$i" ] && run ${m}_doorsweep PROPS=1 STATES=shut,away TAG=${m}_doorsweep python -u code/doorcheck.py $m $i; i=$(ids $m again); [ -n "$i" ] && run ${m}_dooragain PROPS=1 STATES=open,toward,gone TAG=${m}_dooragain python -u code/doorcheck.py $m $i; done
echo DOORS SWEPT
for m in nuke mirage overpass train anubis ancient inferno; do i=$(ids $m glass); [ -n "$i" ] && run ${m}_glasssweep PROPS=1 GLASS=1 TAG=${m}_glasssweep python -u code/doorcheck.py $m $i; done
echo FIRST16 DONE
