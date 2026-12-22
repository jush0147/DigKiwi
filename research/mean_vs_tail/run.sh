#!/usr/bin/env bash
# Run every registered system once, four at a time. Existing results are kept.
set -euo pipefail
cd "$(dirname "$0")/../.."
bin=target/split/release/examples/tail_split
mkdir -p research/mean_vs_tail/results/systems
export bin
xargs -P 4 -L 1 bash -c 'o=research/mean_vs_tail/results/systems/$3-$0.json; test -s $o || { "$bin" "$0" "$1" "$2" "$3" > $o.part && mv $o.part $o; }' < research/mean_vs_tail/systems.txt
