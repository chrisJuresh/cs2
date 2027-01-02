#!/bin/bash
# turns trimmed demos into the site's tables, 60 at a time, as they arrive. Progress: ingest.log; what each batch held: ing_<n>.txt
cd /mnt/bay5/cs2-data
while true; do
  n=$(ls ing_*.txt | sed 's/[^0-9]//g' | sort -n | tail -1)
  # a batch that was cut off is done again
  if [ -f "site/data/new/x_$n/maps.parquet" ]; then
    ls -d trim/*/*de_* | grep -v '\.part' | sed 's#^trim/##' | sort > /tmp/all.$$; cat ing_*.txt | sort > /tmp/had.$$
    comm -23 /tmp/all.$$ /tmp/had.$$ | head -60 > /tmp/next.$$; c=$(wc -l < /tmp/next.$$)
    if [ "$c" -lt 60 ] && ! grep -q 'finished' fetch.log; then sleep 60; continue; fi
    if [ "$c" -lt 60 ] && docker ps --format '{{.Names}}' | grep -qx cs2-trim; then sleep 60; continue; fi
    [ "$c" -eq 0 ] && { echo "$(date +%H:%M) all done" >> ingest.log; exit; }
    n=$((n+1)); mv /tmp/next.$$ ing_$n.txt
  fi
  while [ -f hold ] || [ "$(cat mode 2>/dev/null)" = small ]; do sleep 20; done      # waits while the game server runs
  s=$(date +%s); NW=${NW:-3} MEM=9g ./in.sh python code/ingest.py x_$n $(sed 's#^#/trim/#' ing_$n.txt) >> ingest.log 2>&1
  echo "$(date +%H:%M) batch $n $(wc -l < ing_$n.txt) demos $(( $(date +%s)-s )) s" >> ingest.log
done
