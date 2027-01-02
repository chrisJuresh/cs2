#!/bin/bash
# reads each top-event archive once it is down, then deletes it from the SSD (the PC keeps the full set). Progress: stier.log
cd /mnt/bay5/cs2-data
while true; do
  t=$(ls -tr stier/*.tar.done 2>/dev/null | while read d; do f=${d%.done}; [ -f "$f" ] && { echo "$f"; break; }; done)
  if [ -z "$t" ]; then grep -q '^finished' fetch_stier.log && { echo "$(date +%H:%M) all done" >> stier.log; exit; }; sleep 5; continue; fi
  b=s_$(basename "$t" .tar); s=$(date +%s)
  while [ -f hold ]; do sleep 10; done; if [ "$(cat mode 2>/dev/null)" = small ]; then P="NW=2 MEM=4500m CPUS=3 CPU=64 PT=2"; else P="NW=4 MEM=9g"; fi      # governor.sh says how much is free
  last=$(echo "$b" | grep -oE 'E[0-9]+' | tail -1 | tr -d E); O=; [ -n "$last" ] && [ "$last" -lt 35 ] && O="de_train de_vertigo"      # seasons too old for the other maps (tiers.py)
  env $P ONLY="$O" ./in.sh python code/ingest.py "$b" "/stier/$(basename "$t")" >> stier.log 2>&1
  if [ -f "site/data/new/$b/maps.parquet" ]; then rm -f "$t"; echo "$(date +%H:%M) $b $(( $(date +%s)-s )) s" >> stier.log; elif docker ps -q >/dev/null && [ ! -f "stier/.$b.again" ]; then touch "stier/.$b.again"; echo "$(date +%H:%M) $b stopped, once more" >> stier.log; else echo "$(date +%H:%M) $b FAILED" >> stier.log; mv "$t" "$t.failed"; fi
done
