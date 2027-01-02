#!/bin/bash
# runs a command in the reader image, in the site folder, without network
exec docker run --rm --network none --user 1001:1001 -e HOME=/tmp -e PYTHONUTF8=1 -e MAPS="$ONLY" -e NW=${NW:-5} -e DT=${DT:-0} -e POLARS_MAX_THREADS=${PT:-3} --memory ${MEM:-14g} --cpu-shares ${CPU:-256} --cpus ${CPUS:-16} -v /mnt/bay5/cs2-data/site:/site -v /mnt/bay5/cs2-data/trim:/trim:ro -v /var/tmp/cs2-stier:/stier:ro -w /site cs2-parse:2 "$@"
