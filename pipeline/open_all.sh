#!/bin/bash
# Third pass, doors open and glass broken: the positions whose enemy stood behind a door, then one more try at every lineup that never landed (data/capture/misses2.json, a frozen copy of misses.json).
# Usage (from F:/cs2-data): bash code/open_all.sh
export PYTHONIOENCODING=utf8 SAY=1
pos() { o=data/capture/pos_$1_open_retake; [ -f $o.done ] && return; OPEN=$2 python code/capture_pos.py $1 > $o.out 2>&1; grep -q "positions recorded" $o.out && touch $o.done || echo "$1 positions failed"; echo "$1: $(tail -1 $o.out)"; }
lin() { o=data/capture/$1_retry_open0; [ -f $o.done ] && return; OPEN=1 RETRY=1 python code/capture.py $1 0 999 > $o.out 2>&1; grep -q " recorded " $o.out && touch $o.done || echo "$1 lineups failed"; echo "$1: $(tail -1 $o.out)"; }
pos nuke pos-ct-8,pos-t-10; pos cache pos-ct-8,pos-t-1; pos overpass pos-ct-0
echo POSITIONS DONE
for m in nuke cache overpass train mirage ancient anubis dust2 inferno vertigo; do lin $m; done
echo OPEN DONE
