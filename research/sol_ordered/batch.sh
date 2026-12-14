#!/bin/bash
# Three dedicated logical CPUs; use the same CPU for both phases of each source.
set -eu
cd "$(dirname "$0")"
workers=()
for i in 1 2 3; do
    taskset -c "$i" python3 bench.py "$1" "$2" "$3" "$i" "$((i+3))" &
    workers+=("$!")
done
rc=0
for pid in "${workers[@]}"; do wait "$pid" || rc=1; done
exit "$rc"
