#!/bin/bash
# Last in the queue: film the spots that only matter on another buy. Usage (from F:/cs2-data): bash code/extras.sh <file that says AFTER DONE>
export PYTHONIOENCODING=utf8 PYTHONPATH=code; C=data/capture
until grep -q "AFTER DONE" "$1"; do sleep 3; done
for m in nuke mirage dust2 ancient inferno cache anubis; do EXTRA=1 python code/capture_pos.py $m > $C/pos_${m}_extra.out 2>&1; echo "$(date +%X) $(tail -1 $C/pos_${m}_extra.out)"; done
echo "EXTRAS DONE $(date +%X)"
