#!/bin/bash
set -euo pipefail
here=$(dirname "$0")
bin=$1
out=$2
for i in 0 1; do
    seed=$(python3 -B -c 'import sys;sys.path.insert(0,sys.argv[1]);import check;print(check.seed(int(sys.argv[2])))' "$here" "$i")
    python3 "$here/job.py" "$out" "margin$i" "$((3+i))" "$bin" "$seed" uniform 161 on margin baseline &
    p=$!
    python3 "$here/job.py" "$out" "pair$i" "$((4-i))" "$bin" "$seed" uniform 161 on pair baseline
    wait "$p"
done
