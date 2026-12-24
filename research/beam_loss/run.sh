#!/bin/bash
# The runs of PLAN.md. Finished seeds are skipped. Usage: run.sh PROCESSES
cd "$(dirname "$0")/../.." || exit 1
one() {
    out=research/beam_loss/results/$1.csv.gz; [ -s "$out" ] && exit 0
    (cd n && echo "$1" | nice ./fall narrow.bin none:4:0 300 8 512 > "$1.tmp") && [ "$(tail -1 "n/$1.tmp")" = "E,$1" ] || { echo "FAILED $1"; exit 1; }
    gzip -9nc "n/$1.tmp" > "$out"; echo "done $1 $(date -u +%T)"
    ( flock 9; git add research/beam_loss/results; git commit -q -m "Store the boards of seed $1" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01C7fETNtnXsREtMxfs4qoE1" -- research/beam_loss/results; git push -q -u origin research/opus/beam-loss 2>&1 | grep rejected ) 9> n/lock
}
export -f one
xargs -P "$1" -I{} bash -c 'one {}' < research/beam_loss/seeds.txt
