#!/bin/bash
# unpacks the Singapore archive and the archives in it, one match at a time, without network; it can only write to the SSD folder and to bay 6
cd /mnt/bay5/cs2-data; T=/var/tmp/cs2-rar; O=/mnt/bay6/cs2-data/dem/Malekbennabi3; mkdir -p $T $O
Z="docker run --rm --network none --user 1001:1001 --memory 2g --cpu-shares 256 --cpus 2 --entrypoint /usr/bin/7z -v /usr/bin/7z:/usr/bin/7z:ro -v $PWD/rar/7zip:/usr/lib/7zip:ro -v $PWD/rar:/r:ro -v $T:/t -v $O:/o cs2-parse"
7z l -ba -slt rar/Singapour2026.rar | sed -n 's/^Path = \(.*\.rar\)$/\1/p' | sort -u | while read -r f; do b=$(basename "$f" .rar); [ -f "$O/$b/.ok" ] && continue
  $Z e -y -o/t /r/Singapour2026.rar "$f" < /dev/null > /dev/null && $Z x -y "-o/o/$b" "/t/$b.rar" < /dev/null | grep -E "ERROR|Everything"; ls "$O/$b"/*.dem > /dev/null 2>&1 && touch "$O/$b/.ok"; rm -f "$T/$b.rar"; done
echo unpacked
