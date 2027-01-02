#!/bin/bash
# The throws whose page says a door matters although the map files show none near: throw them in every state. After the dots. log: check/first17.log
cd /f/cs2-data; export PYTHONIOENCODING=utf8 PYTHONPATH=code SAY=; C=data/capture
source <(sed -n '/^up() /,/^run() /p' code/smokes.sh | sed '/^run() /d'); eval "$(sed -n '/^run() /,/^{ echo/p' code/smokes.sh | sed '$d')"
until grep -q "DOTS DONE" check/newspots.log; do sleep 20; done
for m in ancient anubis cache dust2 inferno mirage nuke overpass vertigo; do i=$(python -c "import json; print(','.join(i for i in json.load(open('$C/doorkeep.json')) if i.startswith('$m-')))" | tr -d '\r'); run ${m}_doorkeep PROPS=1 TAG=${m}_doorkeep python -u code/doorcheck.py $m $i; done
echo FIRST17 DONE
