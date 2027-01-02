#!/bin/bash
# The rest of first16.sh, with the door shots for what it finds filmed in between: Nuke's straight away, the rest at the end. Adds to check/first16.log, which ends with FIRST16 DONE
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
ids() { python code/doorids.py $1 $2 | tr -d '\r'; }
shots() { i=$(python - $1 <<'P' | tr -d '\r'
import glob,json,sys
m=sys.argv[1]; have={e['id'] for f in glob.glob(f'data/capture/{m}_doorintro*_log.json') for e in json.load(open(f))}; print(','.join(i for i in json.load(open('data/capture/doorstate.json')) if i.startswith(m+'-') and i not in have))
P
); [ -n "$i" ] && run ${1}_doorintro$2 TAG=${1}_doorintro$2 python -u code/doorintro.py $1 $i; }
run nuke_doorfar PROPS=1 STATES=toward FAR=396,-1350,-376 TAG=nuke_doorfar python -u code/doorcheck.py nuke nuke-t-f158,nuke-t-m168,nuke-t-m247          # the first time the door did not swing the way it was asked to
shots nuke 2; echo NUKE SHOTS DONE
for m in overpass cache; do i=$(ids $m door); [ -n "$i" ] && run ${m}_doorsweep PROPS=1 STATES=shut,away TAG=${m}_doorsweep python -u code/doorcheck.py $m $i; i=$(ids $m again); [ -n "$i" ] && run ${m}_dooragain PROPS=1 STATES=open,toward,gone TAG=${m}_dooragain python -u code/doorcheck.py $m $i; done
echo DOORS SWEPT
for m in nuke mirage overpass train anubis ancient inferno; do i=$(ids $m glass); [ -n "$i" ] && run ${m}_glasssweep PROPS=1 GLASS=1 TAG=${m}_glasssweep python -u code/doorcheck.py $m $i; done
for m in nuke mirage overpass cache train anubis ancient inferno; do shots $m 3; done
echo FIRST16 DONE
