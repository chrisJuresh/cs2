#!/bin/bash
# Last stills: blocked or bannered where-to-stand pictures again, five hidden ones from new sides, and the look-down ones that show the match banner. Usage (from F:/cs2-data): bash code/stills2.sh
export PYTHONIOENCODING=utf8 PYTHONPATH=code
LIST=data/capture/stand_redo2.json SET=standredob python code/standredo.py film
LIST=data/capture/stand_alt.json SET=standredoc OFF=3 python code/standredo.py film
IDS=dust2-t-f278,dust2-t-f207,dust2-t-f212,dust2-t-f217,dust2-t-f319 GROUND=1 TAG=groundredo_dust2 python code/stands.py dust2 | tail -1
echo "STILLS2 DONE $(date +%X)"
