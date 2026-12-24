#!/bin/bash
# The runs of DEPTH.md in the order of depth/seeds.txt. Finished groups are skipped. Usage: depth.sh PROCESSES
cd "$(dirname "$0")/../.." || exit 1
unset TILT WORLDS EVEN
one() {
    out=research/rare/depth/$1/$2; mkdir -p "$(dirname "$out")"
    [ -s "$out.txt" ] && return 0
    [ "$(date -u +%Y%m%d%H%M)" -ge 202612250215 ] && return 0
    net=none; [ "$1" = narrow ] && net=narrow.bin
    TIMEFORMAT='%U,%S,%R'
    { time (cd n && echo "$2" | nice ./rare small.bin+big.bin $net:4:0 -7.793,1.8533,1.235,0.648,0.4789 161 64 > "$1-$2.tmp" 2> "$1-$2.err"); } 2> "n/$1-$2.cpu"
    if [ ! -s "n/$1-$2.tmp" ] || [ -s "n/$1-$2.err" ]; then echo "FAILED $1 $2"; cat "n/$1-$2.err"; return 1; fi
    mv "n/$1-$2.cpu" "$out.cpu"; mv "n/$1-$2.tmp" "$out.txt"; echo "done $1 $2 $(cat "$out.cpu") $(date -u +%T)"
    (
        flock 9
        git add research/rare/depth
        git commit -q -m "Store $1 $2" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01C7fETNtnXsREtMxfs4qoE1" -- research/rare/depth
        for i in 1 2 3; do git push -q -u origin research/opus/rare-depth 2>&1 | grep -q rejected || break; sleep 5; done
    ) 9> n/lock
}
export -f one
xargs -P "$1" -L 1 bash -c 'one $0 $1' < research/rare/depth/seeds.txt
