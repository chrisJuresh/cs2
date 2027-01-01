#!/bin/bash
# Last stills: blocked or bannered where-to-stand pictures again, five hidden ones from new sides, and the look-down ones that show the match banner. Usage (from F:/cs2-data): bash code/stills2.sh
export PYTHONIOENCODING=utf8 PYTHONPATH=code
for n in 1 2; do python code/gaps.py | tr -d '\r' > check/gaps.txt; while read -r m ids <&3; do       # throws a dropped connection cost, before the pictures
  t=${m}_retry_heldrest_gap$n; SAY=1 RESHOOT=heldrest IDS=$ids TAG=$t python code/capture.py $m > data/capture/$t.out 2>&1; echo "$(date +%X) $t: $(tail -1 data/capture/$t.out)"
done 3< check/gaps.txt; done
echo "GAPS DONE $(date +%X)"
LIST=data/capture/stand_redo2.json SET=standredob python code/standredo.py film
LIST=data/capture/stand_alt.json SET=standredoc OFF=3 python code/standredo.py film
IDS=dust2-t-f278,dust2-t-f207,dust2-t-f212,dust2-t-f217,dust2-t-f319 GROUND=1 TAG=groundredo_dust2 python code/stands.py dust2 | tail -1
echo "STILLS2 DONE $(date +%X)"
