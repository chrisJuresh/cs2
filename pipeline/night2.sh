#!/bin/bash
# When the clips are cut and the last stills are filmed: make the retake lists, record them, and cut as each map finishes. Usage (from F:/cs2-data): bash code/night2.sh
export PYTHONIOENCODING=utf8 PYTHONPATH=code; C=data/capture
until grep -q "FOLLOWED" check/follow.log && grep -q "STILLS2 DONE" $C/stills2.log; do sleep 2; done
for o in $C/*_retry_heldrest_gap?.out; do grep -q " recorded " $o && ! grep -q "connection lost" $o && touch ${o%.out}.done; done
python code/results.py | tail -1; python code/retake_lists.py
echo "$(date +%X) retakes start" > $C/retakes.log
END="RETAKES DONE" LOG=retakes nice -n 19 bash code/follow2.sh site > check/follow2.log 2>&1 &
bash code/retakes.sh nuke overpass cache mirage dust2 inferno ancient train anubis vertigo 2>&1 | tee -a $C/retakes.log
wait; echo "NIGHT2 DONE $(date +%X)"
