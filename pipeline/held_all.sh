#!/bin/bash
# The five maps the open-door retry had not reached, then every run-up again with the crosshair held on the mark (held1: a degree or more off, and blocked landing cameras; held2: half a degree; held3: missed by the first list; held4: 0.15 to half a degree, which the player could see from 0.28). Skips what is done. Usage (from F:/cs2-data): bash code/held_all.sh
export PYTHONIOENCODING=utf8 SAY=1
run() { o=data/capture/$1; [ -f $o.done ] && return; shift; env "$@" > $o.out 2>&1; grep -q " recorded " $o.out && ! grep -q "connection lost" $o.out && touch $o.done || echo "$o failed"; echo "$o: $(tail -1 $o.out)"; }
for m in ancient anubis dust2 inferno vertigo; do run ${m}_retry_open0 OPEN=1 RETRY=1 python code/capture.py $m 0 999; run ${m}_retry_held1 RESHOOT=held1 python code/capture.py $m; done
for m in mirage cache nuke overpass train; do run ${m}_retry_held1 RESHOOT=held1 python code/capture.py $m; done
echo HELD1 DONE
for m in mirage ancient dust2 inferno nuke anubis overpass cache train vertigo; do run ${m}_retry_held2 RESHOOT=held2 python code/capture.py $m; done
for m in mirage nuke cache overpass train anubis; do run ${m}_retry_held3 RESHOOT=held3 python code/capture.py $m; done
for m in mirage ancient dust2 inferno nuke anubis overpass cache train vertigo; do run ${m}_retry_held4 RESHOOT=held4 python code/capture.py $m; done
echo HELD DONE
