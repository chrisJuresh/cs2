#!/bin/bash
# reads the chosen demos (fetch_list.json) again as clean batches, so the matches left out and early faults are gone. Usage on the server: bash good.sh
cd /mnt/bay5/cs2-data; while docker ps --format '{{.Names}}' | grep -qx cs2-trim; do sleep 3; done; tmux kill-session -t cs2ingest 2>/dev/null
mkdir -p site/old/new; for d in frames smokes tracks kits; do mkdir -p site/old/$d; mv site/data/$d/x_* site/old/$d/; done; mv site/data/throws_x_* site/old/; mv site/data/new/x_* site/old/new/
python3 - <<'P'
import json,glob
G={o['path'] for o in json.load(open('fetch_list.json'))}; K=sorted('/'.join(f.split('/')[1:3]) for f in glob.glob('trim/*/*de_*/header.json') if json.load(open(f))['path'] in G); print(len(K),'maps')
for i in range(4): open(f'good_{i}.txt','w').write('\n'.join(K[i::4])+'\n')
P
for i in 0 1 2 3; do echo $i; done | xargs -P 2 -I{} bash -c 'NW=3 MEM=6g CPU=256 ./in.sh python code/ingest.py x_g{} $(sed "s#^#/trim/#" good_{}.txt) > good_{}.log 2>&1; echo "$(date +%T) batch {} $?"'
echo "$(date +%T) read"
