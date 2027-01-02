#!/bin/bash
# looks at every round that is prepared and was not looked at before. Usage: bash sight.sh [jobs] [maps...]
cd /mnt/bay5/cs2-data; J=${1:-6}; shift; MAPS="${*:-ancient anubis cache dust2 inferno mirage nuke overpass train vertigo}"
docker run --rm --name cs2-sight --network none --user 1001:1001 --memory ${SMEM:-13g} --cpu-shares ${CPU:-256} --cpus ${CPUS:-16} -v $PWD/site:/site -w /site node:22-slim bash -c "cd render; export ROOT=/site/; for m in $MAPS; do for d in contact contact_rest; do [ -f ../data/\$d/de_\$m.json ] && for s in 0 1 2 3 4 5; do echo \$d \$m \$s; done; done; done | xargs -P $J -L1 bash -c 'DIR=\$0 node --max-old-space-size=7000 contact5.mjs \$1 \$2 6'"
