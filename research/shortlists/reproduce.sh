#!/usr/bin/env bash
set -euo pipefail
Q=research/shortlists
b=${1:?use a fresh path for outputs}
[[ ! -e "$b" ]] || { echo 'Use an unused output path' >&2; exit 2; }
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -c 'assert __debug__'
mode=${2:-all}
if [[ $mode == games ]];then
    bash "$Q/build.sh" "$b" host
    python3 -u "$Q/panel_run.py" repeat "$b" "$Q/blind"
else
    bash "$Q/build.sh" "$b"
fi
bash research/delay/build.sh "$b/check"
python3 research/deadline_cost/regression.py "$b/check"
if [[ $mode == proof ]];then
    python3 "$Q/proof.py" "$b" "$b/dev"
else
    python3 -u "$Q/development.py" "$b" "$b/dev"
fi
python3 "$Q/figure.py" "$b/dev" "$b"
python3 "$Q/last_slot.py" "$b" "$b/dev"
cmp "$Q/four.svg" "$b/four.svg"
cmp "$Q/dev/last.json" "$b/dev/last.json"
cmp "$Q/dev/proof.json" "$b/dev/proof.json"
if [[ $mode == proof ]];then echo "Matched both examples."; exit 0; fi
python3 -u "$Q/panel_run.py" analyze "$b" "$Q/blind" "$b/data"
g++ -std=c++20 -O3 -march=native -Wall -Wextra -iquote "$b" -Iresearch/stop_search "$Q/follow.cpp" -o "$b/follow6"
python3 -u "$Q/follow6.py" "$b" "$Q/blind" "$b/data" "$b/data"
bash "$Q/overlap.sh" "$b" "$b/data"
for f in "$Q"/data/* "$Q"/dev/*/*;do
    [[ $f == */clock.csv.gz ]] && continue
    other="$b/${f#"$Q"/}"
    if [[ $f == *.gz ]];then
        gzip -t "$f" "$other"
        cmp <(gzip -dc "$f") <(gzip -dc "$other")
    else
        cmp "$f" "$other"
    fi
done
echo "All deterministic evidence matches."
