#!/bin/bash
# The last two hidden spots, from hand-placed cameras. Usage (from F:/cs2-data): bash code/stills3.sh <first CAM for ancient-ct-m073> <first CAM for cache-t-m221>
export PYTHONIOENCODING=utf8 PYTHONPATH=code
for n in 0 1 2; do L=; [ $n -gt 0 ] && L=1; IDS=ancient-ct-m073 CAM=$(($1+n)) TAG=stillsd${n}_ancient NOLOAD=$L python code/stands.py ancient 2>&1 | tail -1; done
for n in 0 1 2; do L=; [ $n -gt 0 ] && L=1; IDS=cache-t-m221 CAM=$(($2+n)) TAG=stillsd${n}_cache NOLOAD=$L python code/stands.py cache 2>&1 | tail -1; done
echo "STILLS3 DONE"
