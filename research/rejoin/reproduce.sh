#!/usr/bin/env bash
set -euo pipefail
P=research/rejoin
out=${1:?fresh output directory}
[[ ! -e "$out" ]] || { echo "Use a fresh output path" >&2; exit 2; }
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
bash "$P/build.sh" "$out"
bash research/delay/build.sh "$out"
python3 research/deadline_cost/regression.py "$out"
python3 -c 'assert __debug__, "Turn Python assertions on"'
python3 -u "$P/run_rejoin.py" "$out" "$out/data"
python3 "$P/diagram.py" "$out/data"
python3 "$P/candidates.py" "$out/data"
for f in "$P"/data/*;do
    other="$out/data/${f##*/}"
    if [[ $f == *.gz ]];then
        gzip -t "$f" "$other"
        cmp <(gzip -dc "$f") <(gzip -dc "$other")
    else
        cmp "$f" "$other"
    fi
done
echo "Matched all rejoin evidence."
