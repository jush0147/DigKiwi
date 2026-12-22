#!/usr/bin/env bash
# Four games per block from two piece orders and two garbage orders. Finished files are kept.
set -euo pipefail
cd "$(dirname "$0")"
export bin=${BIN:-../../target/release/examples/luck}
mkdir -p results/cross
xargs -P "${JOBS:-4}" -L 1 bash -c 'o=results/cross/$0-$1.csv; test -s $o || { $bin cross $0 $1 $2 > $o.part && mv $o.part $o; }' < cross.txt
