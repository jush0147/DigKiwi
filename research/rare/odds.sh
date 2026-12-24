#!/bin/bash
# The runs of ODDS.md in the order of odds/seeds.txt. Usage: odds.sh PROCESSES
cd "$(dirname "$0")/../.." || exit 1
unset TILT WORLDS EVEN
one() {
    out=research/rare/odds/$1
    [ -s "$out.txt" ] && return 0
    [ "$(date -u +%Y%m%d%H%M)" -ge 202612250230 ] && return 0
    TIMEFORMAT='%U,%S,%R'
    { time (cd n && echo "$1" | nice ./rare small.bin+big.bin none:4:0 -7.793,1.8533,1.235,0.648,0.4789 156 64 > "$1.tmp" 2> "$1.err"); } 2> "n/$1.cpu"
    if [ ! -s "n/$1.tmp" ] || [ -s "n/$1.err" ]; then echo "FAILED $1"; cat "n/$1.err"; return 1; fi
    mv "n/$1.cpu" "$out.cpu"; mv "n/$1.tmp" "$out.txt"; echo "done $1 $(cat "$out.cpu") $(date -u +%T)"
    (
        flock 9
        git add research/rare/odds
        git commit -q -m "Store $1" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01C7fETNtnXsREtMxfs4qoE1" -- research/rare/odds
        git push -q -u origin research/opus/record-odds 2>&1 | grep rejected
    ) 9> n/lock
}
export -f one
xargs -P "$1" -I{} bash -c 'one {}' < research/rare/odds/seeds.txt
