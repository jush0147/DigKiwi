#!/usr/bin/env bash
# run.sh games|systems. Runs every registered line once, four at a time unless JOBS is set. Finished files are kept.
set -euo pipefail
cd "$(dirname "$0")"
export bin=${BIN:-../../target/release/examples/restart_trails}
mkdir -p results/games results/systems
xargs -P "${JOBS:-4}" -L 1 bash -c 'if [ $0 = plain ]; then o=results/games/$3-$1.jsonl; else o=results/systems/$1.jsonl; fi
  test -s $o || { $bin $0 $1 $2 $3 > $o.part && mv $o.part $o; }' < $1.txt
