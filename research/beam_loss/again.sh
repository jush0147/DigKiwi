#!/bin/bash
# The runs of AGAIN.md. Finished seeds are skipped. Usage: again.sh PROCESSES
cd "$(dirname "$0")/../.." || exit 1; mkdir -p research/beam_loss/again
one() {
    seed=${1%% *}; out=research/beam_loss/again/$seed.csv; [ -s "$out" ] && exit 0
    (cd n && echo "$1" | nice ./fall_again narrow.bin none:4:0 8 64 8 > "again-$seed.tmp") && [ "$(tail -1 "n/again-$seed.tmp")" = "E,$seed" ] && mv "n/again-$seed.tmp" "$out" && echo "done $seed $(date -u +%T)"
}
export -f one
xargs -P "$1" -d '\n' -I{} bash -c 'one "{}"' < research/beam_loss/changed.txt
