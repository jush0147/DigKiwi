#!/bin/bash
set -euo pipefail
here=$(dirname "$0")
bin=$1
out=$2
i=$3
order=(baseline linear linear baseline check)
if [[ $i == 1 ]]; then order=(linear baseline baseline linear check); fi
ref="$here/../data/full-$i-j.gz"
seed=$(python3 -c 'import sys,json,gzip;print(json.loads(gzip.open(sys.argv[1]).readline())["seed"])' "$ref")
for k in "${!order[@]}"; do
    gzip -dc "$ref" | python3 "$here/job.py" "$out" "p$i-$k" "$((3+i))" "$bin" "$seed" uniform probe on margin "${order[k]}"
done
