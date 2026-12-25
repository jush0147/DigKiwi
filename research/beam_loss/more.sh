#!/bin/bash
# The second runs of AGAIN.md. Finished seeds are skipped. Usage: more.sh PROCESSES
cd "$(dirname "$0")/../.." || exit 1; mkdir -p research/beam_loss/more
one() {
    seed=${1%% *}; out=research/beam_loss/more/$seed.csv; [ -s "$out" ] && exit 0
    (cd n && echo "$1" | nice ./fall_more narrow.bin none:4:0 8 0 24 1000 > "more-$seed.tmp") && [ "$(tail -1 "n/more-$seed.tmp")" = "E,$seed" ] && mv "n/more-$seed.tmp" "$out" && echo "done $seed $(date -u +%T)"
}
export -f one
xargs -P "$1" -d '\n' -I{} bash -c 'one "{}"' < research/beam_loss/changed.txt
