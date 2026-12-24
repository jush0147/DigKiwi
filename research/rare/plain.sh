#!/bin/bash
# The runs of PLAIN.md, four at a time. Every group is committed and pushed once done; finished ones are skipped.
# Usage: plain.sh A | B | C FIRST LAST | D   (needs n/small.bin, n/big.bin and the built example)
cd "$(dirname "$0")/../.." || exit 1
unset TILT WORLDS EVEN
export ROOT=$PWD STEP=$1 JUDGE=small.bin+big.bin FIT=-7.793,1.8533,1.235,0.648,0.4789
one() {
    out=research/rare/plain/$STEP/$1; mkdir -p "$(dirname "$out")"
    [ -s "$out.txt" ] && [ -s "$out.cpu" ] && return 0
    case $STEP in A) set -- "$1" trace;; B) set -- "$1" "$FIT" 175 24;; C) set -- "$1" "$FIT" 163 64;; D) set -- "$1" "$FIT" 167 48;; esac
    seed=$1; shift
    TIMEFORMAT='%U,%S,%R'
    { time (cd n && echo "$seed" | "$ROOT/target/release/examples/rare" $JUDGE none:4:0 "$@" > "../$out.tmp" 2> "../$out.err"); } 2> "$out.cpu"
    if [ ! -s "$out.tmp" ] || [ -s "$out.err" ]; then echo "FAILED $STEP $seed"; cat "$out.err"; rm -f "$out.cpu"; return 1; fi
    mv "$out.tmp" "$out.txt"; rm "$out.err"; echo "done $STEP $seed $(cat "$out.cpu") $(date -u +%T)"
    (
        flock 9
        git add "$out.txt" "$out.cpu"
        git commit -q -m "Store plain $STEP $seed" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01C7fETNtnXsREtMxfs4qoE1" -- "$out.txt" "$out.cpu"
        for i in 1 2 3 4; do git push -q -u origin research/opus/rare-plain && break; sleep $((2 ** i)); done
    ) 9> .git/plain.lock
}
export -f one
case $STEP in
    A) head -4 research/leaf/seeds.txt;;
    B) seq 72101 72108;;
    D) seq 72201 72208;;
    C) seq "$2" "$3";;
esac | xargs -P 4 -I{} bash -c 'one {}'
