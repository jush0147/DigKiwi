#!/bin/bash
# The runs of REAL.md, round by round. Finished parts are skipped. Usage: real.sh PROCESSES
cd "$(dirname "$0")/../.." || exit 1
one() {
    out=research/variance/real/$1-$2.csv; [ -s "$out" ] && exit 0; [ "$(date -u +%Y%m%d%H%M)" -ge 202612250542 ] && exit 0
    sed -n "$(($2 * 4 + 1)),$(($2 * 4 + 4))p" research/variance/real/boards.csv | (cd n && nice ./spread_replay narrow.bin $(($1 * 10)) $(($1 * 10 + 10))) > "n/real-$1-$2.tmp" && [ "$(tail -1 "n/real-$1-$2.tmp")" = E ] && mv "n/real-$1-$2.tmp" "$out" && echo "done $1 $2 $(date -u +%T)"
}
export -f one
for r in 0 1 2 3 4 5; do for c in $(seq 0 15); do echo $r $c; done; done | xargs -P "$1" -L 1 bash -c 'one $0 $1'
