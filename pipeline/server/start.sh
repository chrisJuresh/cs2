#!/bin/bash
# (Re)starts the downloads and the reader. Everything resumes where it was. Usage on the server: bash /mnt/bay5/cs2-data/start.sh
cd /mnt/bay5/cs2-data || exit 1
for s in cs2fetch cs2stier cs2sread cs2ingest; do tmux kill-session -t $s 2>/dev/null; done; docker rm -f cs2-trim >/dev/null 2>&1; pkill -f '^curl .*-o (fast|dem|stier)/'; sleep 1
rm -rf trim/*/*.part; rm -f dem/*/*.part dem/*/*.move; touch fetch.log; sed -i '/finished/d' fetch.log
mkdir -p /var/tmp/cs2-fast; ln -sfn /var/tmp/cs2-fast fast      # not the home folder: that is backed up every night
[ -d ~/cs2-fast ] && { mv ~/cs2-fast/* /var/tmp/cs2-fast/ 2>/dev/null; rmdir ~/cs2-fast; }
mkdir -p /var/tmp/cs2-stier; ln -sfn /var/tmp/cs2-stier stier
tmux new-session -d -s cs2stier "python3 -u fetch_stier.py >> fetch_stier.log 2>&1"; tmux new-session -d -s cs2sread ./stier_loop.sh; tmux new-session -d -s cs2ingest ./ingest_loop.sh
tmux new-session -d -s cs2fetch "nice python3 fetch.py >> fetch.log 2>&1"
docker run -d --name cs2-trim --restart on-failure --network none --user 1001:1001 -e HOME=/tmp -e NW=${NW:-6} -e POLARS_MAX_THREADS=4 -e RAYON_NUM_THREADS=4 --memory 18g --memory-swap 18g --cpus 13 --cpu-shares 256 -v $PWD:/data -v /var/tmp/cs2-fast:/var/tmp/cs2-fast -v /mnt/bay6/cs2-data/dem:/mnt/bay6/cs2-data/dem:ro cs2-parse python -u trim.py >/dev/null && echo started
