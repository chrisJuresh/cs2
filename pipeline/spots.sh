#!/bin/bash
# New spots that did not come out the first time. Usage (from F:/cs2-data): bash code/spots.sh
export PYTHONIOENCODING=utf8 PYTHONPATH=code; C=data/capture
do_() { m=$1; t=$2; shift 2; tasklist | grep -qi cs2.exe || python code/behind.py launch | tail -1
  env "$@" > $C/$t.out 2>&1; echo "$(date +%X) $t: $(tail -1 $C/$t.out)"; rm -f $C/${t}_t0.json $C/${t}_toasts.json; python code/toasts.py $t | tail -1; python code/cut_pos.py $m site $t | tail -1; }
do_ inferno pos_inferno_extra_retake EXTRA=1 python code/capture_pos.py inferno
do_ nuke pos_nuke_open_retake2 OPEN=pos-ct-100 SUFFIX=2 python code/capture_pos.py nuke                          # the enemy comes through the orange door
do_ dust2 pos_dust2_extra_retake2 EXTRA=1 LATE=1 SUFFIX=2 python code/capture_pos.py dust2 ct:102                # the enemy comes over the top of mid
echo "SPOTS DONE $(date +%X)"
