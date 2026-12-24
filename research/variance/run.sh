#!/bin/bash
# The runs of PLAN.md. Finished seeds are skipped. Usage: run.sh PROCESSES
cd "$(dirname "$0")/../.." || exit 1
one() {
    out=research/variance/results/$1.csv; [ -s "$out" ] && exit 0
    (cd n && echo "$1" | nice ./spread narrow.bin 50 0.3 8 16 8 > "$1.tmp") && tail -1 "n/$1.tmp" | grep -q "^E,$1,.*,50$" || { echo "FAILED $1"; exit 1; }
    mv "n/$1.tmp" "$out"; echo "done $1 $(date -u +%T)"
    ( flock 9; git add research/variance/results; git commit -q -m "Store the boards of seed $1" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01C7fETNtnXsREtMxfs4qoE1" -- research/variance/results; git push -q -u origin research/opus/variance-choice 2>&1 | grep rejected ) 9> n/lock
}
export -f one
xargs -P "$1" -I{} bash -c 'one {}' < research/variance/seeds.txt
