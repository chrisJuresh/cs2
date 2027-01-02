#!/bin/bash
# Keeps the counting out of everyone's way: while someone plays on the game server, every job of ours gets little processor time; when memory runs low they stop. Usage on the server: bash governor.sh   (tmux session cs2gov)
cd /mnt/bay5/cs2-data; was=; n=0
mine(){ docker ps -q --filter ancestor=cs2-parse:2 --filter ancestor=cs2-parse --filter ancestor=node:22-slim; }
while true; do
  free=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  if [ -n "$(docker ps -q --filter name=^atm10-server$ --filter status=running)" ]; then now=small; else now=full; fi      # it pauses itself when nobody plays
  [ "$now" != "$was" ] && { echo "$(date +%T) $now, $free MB free"; was=$now; echo $now > mode; }
  for c in $(mine); do [ $now = small ] && docker update --cpus 2 --cpu-shares 32 $c >/dev/null || docker update --cpus 16 --cpu-shares 256 $c >/dev/null; done
  if [ "$free" -lt 2000 ]; then n=$((n+1)); [ $n -ge 2 ] && { echo "$(date +%T) only $free MB free, stopping the newest job"; mine | head -1 | xargs -r docker kill >/dev/null; n=0; }; else n=0; fi
  sleep 8
done
